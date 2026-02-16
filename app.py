import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import gradio as gr
import plotly.express as px
from scipy.stats import linregress
import os

sns.set_style("whitegrid")

# === Feature 1: Enhanced Data Loading + Cleaning + Excel Persistence ===

CLEANED_EXCEL_PATH = "cleaned_swiggy_data.xlsx"
RAW_CSV_PATH = "swiggy (1).csv"

def load_and_clean_data(force_reload=False):
    """
    Loads the raw CSV, cleans it, and saves/loads from Excel for efficiency.
    If cleaned Excel exists and force_reload=False, loads from Excel directly.
    """
    # Check if cleaned Excel already exists and we don't want to reprocess
    if os.path.exists(CLEANED_EXCEL_PATH) and not force_reload:
        print(f"Loading cleaned data from '{CLEANED_EXCEL_PATH}' (faster on repeat runs)...")
        try:
            df = pd.read_excel(CLEANED_EXCEL_PATH)
            print(f"Cleaned data loaded from Excel: {df.shape[0]} rows, {df.shape[1]} columns")
            return df
        except Exception as e:
            print(f"Error reading Excel file: {e}. Falling back to raw CSV processing.")

    # Otherwise, process raw CSV
    print("Loading raw data from CSV...")
    if not os.path.exists(RAW_CSV_PATH):
        raise gr.Error(f"Raw file '{RAW_CSV_PATH}' not found. Please ensure it's in the working directory.")

    df = pd.read_csv(RAW_CSV_PATH)

    initial_rows = len(df)
    print(f"Raw data loaded: {initial_rows} rows, {df.shape[1]} columns")

    # Drop unnecessary columns
    cols_to_drop = ['Unnamed: 0', 'rider_id']
    df = df.drop(columns=[col for col in cols_to_drop if col in df.columns])

    # Handle missing values
    # Numerical: fill with median
    numerical_cols = ['age', 'ratings', 'multiple_deliveries', 'pickup_time_minutes', 'order_time_hour']
    for col in numerical_cols:
        if col in df.columns:
            median_val = df[col].median()
            df[col].fillna(median_val, inplace=True)

    # Categorical: fill with 'Unknown'
    categorical_cols = ['weather', 'traffic', 'festival', 'city_type', 'order_time_of_day']
    for col in categorical_cols:
        if col in df.columns:
            df[col].fillna('Unknown', inplace=True)

    # Critical geospatial/distance columns: drop rows with missing values
    critical_cols = ['restaurant_latitude', 'restaurant_longitude',
                     'delivery_latitude', 'delivery_longitude', 'distance']
    before_drop = len(df)
    df.dropna(subset=critical_cols, inplace=True)
    dropped = before_drop - len(df)
    print(f"Dropped {dropped} rows ({dropped/initial_rows:.1%}) due to missing location/distance")

    # Feature Engineering
    df['Is_Late'] = (df['time_taken'] > 45).astype(int)
    df['order_date'] = pd.to_datetime(df['order_date'], errors='coerce')

    # Ensure correct types
    if 'vehicle_condition' in df.columns:
        df['vehicle_condition'] = df['vehicle_condition'].astype(int)
    df['multiple_deliveries'] = df['multiple_deliveries'].astype(int)
    if 'is_weekend' in df.columns:
        df['is_weekend'] = df['is_weekend'].astype(bool)

    # Save cleaned version to Excel for future use
    print(f"Saving cleaned dataset to '{CLEANED_EXCEL_PATH}' for faster future loads...")
    try:
        df.to_excel(CLEANED_EXCEL_PATH, index=False)
        print(f"Cleaned data successfully saved to Excel ({len(df)} rows).")
    except Exception as e:
        print(f"Could not save Excel file: {e}")

    print(f"Final cleaned dataset ready: {df.shape[0]} rows, {df.shape[1]} columns")
    return df

# Load data (will use Excel if available, otherwise process and save)
df = load_and_clean_data()

# === Dashboard Analysis Function (updated for new data) ===
def analyze_swiggy():
    outputs = []

    outputs.append(gr.Markdown(f"### 📊 Swiggy Real Delivery Analysis ({len(df):,} Orders)"))
    outputs.append(gr.Dataframe(df.head(10), label="Sample Orders"))

    # Key Statistics
    outputs.append(gr.Markdown("### Key Statistics"))
    stats_cols = ['time_taken', 'distance', 'ratings', 'age', 'multiple_deliveries']
    stats_summary = df[stats_cols].agg(['mean', 'median', 'std']).round(2)
    outputs.append(gr.Dataframe(stats_summary))

    # Late Delivery Insights
    late_prob = df['Is_Late'].mean()
    city_late = df.groupby('city_name')['Is_Late'].mean().sort_values(ascending=False).head(10)
    outputs.append(gr.Markdown(f"**Overall Late Delivery Rate: {late_prob:.1%}**"))
    outputs.append(gr.Dataframe(city_late.reset_index().rename(columns={'Is_Late': 'Late Probability'})))

    # Correlation
    corr_result = linregress(df['distance'], df['time_taken'])
    corr = corr_result.rvalue
    outputs.append(gr.Markdown(f"**Correlation: Distance ↔ Time Taken = {corr:.2f}**"))

    # Plots
    fig1, ax = plt.subplots(figsize=(9, 5))
    sns.histplot(df['time_taken'], kde=True, bins=25, color='teal', ax=ax)
    ax.set_title('Distribution of Delivery Time (Minutes)')
    ax.axvline(45, color='red', linestyle='--', label='Late Threshold (45 min)')
    ax.legend()
    outputs.append(gr.Plot(fig1))

    fig2 = px.bar(city_late.reset_index(), x='city_name', y='Is_Late',
                  title='Top 10 Cities by Late Delivery Probability',
                  labels={'Is_Late': 'Late Probability', 'city_name': 'City'},
                  color='Is_Late', color_continuous_scale='Oranges')
    outputs.append(gr.Plot(fig2))

    fig3 = px.scatter(df.sample(min(5000, len(df))), x='distance', y='time_taken',
                      color='traffic', size='multiple_deliveries',
                      hover_data=['weather', 'city_name'],
                      title=f'Delivery Time vs Distance (R = {corr:.2f})')
    fig3.add_hline(y=45, line_dash="dash", line_color="red")
    outputs.append(gr.Plot(fig3))

    outputs.append(gr.Markdown("### Additional Insights"))

    fig4 = px.box(df, x='weather', y='time_taken', color='weather',
                  title='Delivery Time by Weather Conditions')
    outputs.append(gr.Plot(fig4))

    fig5 = px.pie(values=df['type_of_order'].value_counts().values,
                  names=df['type_of_order'].value_counts().index,
                  title='Order Type Distribution')
    outputs.append(gr.Plot(fig5))

    fig6 = px.violin(df, x='multiple_deliveries', y='time_taken',
                     color='festival', box=True,
                     title='Impact of Multiple Deliveries & Festivals on Time')
    outputs.append(gr.Plot(fig6))

    return outputs


# === Gradio Interface ===
with gr.Blocks(title="Swiggy Delivery Insights", theme=gr.themes.Soft()) as demo:
    gr.Markdown("# 🍛 Swiggy Delivery Performance Dashboard")
    gr.Markdown("""
    Real-world analysis of 45k+ food delivery orders.  
    **Cleaned data is automatically saved as `cleaned_swiggy_data.xlsx`** for faster reloads in future sessions.
    """)

    with gr.Column():
        with gr.Row():
            btn_run = gr.Button("🚀 Run Full Analysis", variant="primary", size="lg")
            btn_reload = gr.Button("🔄 Reload & Reprocess Data", variant="secondary")

        outputs_list = [
            gr.Markdown(), gr.Dataframe(),
            gr.Markdown(), gr.Dataframe(),
            gr.Markdown(), gr.Dataframe(),
            gr.Markdown(),
            gr.Plot(), gr.Plot(), gr.Plot(),
            gr.Markdown(),
            gr.Plot(), gr.Plot(), gr.Plot()
        ]

        btn_run.click(fn=analyze_swiggy, outputs=outputs_list)
        btn_reload.click(fn=lambda: load_and_clean_data(force_reload=True),
                         outputs=gr.State())  # Triggers reload

demo.launch()