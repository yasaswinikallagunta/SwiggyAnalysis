import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
import plotly.express as px
import gradio as gr
import os
from scipy.stats import linregress

sns.set_style("whitegrid")

# Paths
CLEANED_EXCEL_PATH = "cleaned_swiggy_data (1).xlsx"
RAW_CSV_PATH = r"C:\Users\kalla\OneDrive\Desktop\Swiggy\swiggy (1).csv"

def load_and_clean_data(force_reload=False):
    """Load cleaned Excel if available, otherwise process raw CSV and save cleaned version."""
    if os.path.exists(CLEANED_EXCEL_PATH) and not force_reload:
        try:
            df = pd.read_excel(CLEANED_EXCEL_PATH)
            return df, f"Loaded cleaned data from Excel: {df.shape[0]:,} rows × {df.shape[1]} columns"
        except Exception as e:
            status = f"Excel load failed ({e}). Processing raw CSV..."

    if not os.path.exists(RAW_CSV_PATH):
        raise gr.Error(f"Raw file '{RAW_CSV_PATH}' not found. Please place it in the working directory.")

    df = pd.read_csv(RAW_CSV_PATH)
    initial_rows = len(df)

    # Drop unnecessary columns
    df.drop(columns=[col for col in ['Unnamed: 0', 'rider_id'] if col in df.columns], inplace=True)

    # Fill numerical columns with median
    num_cols = ['age', 'ratings', 'multiple_deliveries', 'pickup_time_minutes', 'order_time_hour', 'distance', 'time_taken']
    for col in num_cols:
        if col in df.columns:
            df[col].fillna(df[col].median(), inplace=True)

    # Fill categorical with 'Unknown'
    cat_cols = ['weather', 'traffic', 'festival', 'city_type', 'order_time_of_day', 'type_of_order', 'city_name']
    for col in cat_cols:
        if col in df.columns:
            df[col].fillna('Unknown', inplace=True)

    # Drop rows missing critical geospatial data
    critical = ['restaurant_latitude', 'restaurant_longitude', 'delivery_latitude', 'delivery_longitude', 'distance']
    df.dropna(subset=critical, inplace=True)

    # Feature Engineering
    df['Is_Late'] = (df['time_taken'] > 45).astype(int)
    df['order_date'] = pd.to_datetime(df['order_date'], errors='coerce')
    if 'vehicle_condition' in df.columns:
        df['vehicle_condition'] = df['vehicle_condition'].astype(int)
    df['multiple_deliveries'] = df['multiple_deliveries'].astype(int)

    # Save cleaned data
    try:
        df.to_excel(CLEANED_EXCEL_PATH, index=False)
        save_msg = f"Cleaned data saved to Excel ({len(df):,} rows)"
    except Exception as e:
        save_msg = f"Could not save Excel: {e}"

    status = f"Processed raw CSV → Cleaned dataset ready!\n" \
             f"Dropped {initial_rows - len(df):,} rows due to missing critical data\n" \
             f"{save_msg}"

    return df, status


# Global df for analysis (will be updated on reload)
df = None
status_msg = ""

def run_visualization_analysis():
    global df, status_msg
    df, status_msg = load_and_clean_data(force_reload=False)

    # Key stats
    late_rate = df['Is_Late'].mean()
    corr = linregress(df['distance'], df['time_taken']).rvalue

    # === Outputs List ===
    outputs = []

    # Header
    outputs.append(gr.Markdown(f"### Feature 2: End-to-End Data Handling & Visualization"))
    outputs.append(gr.Markdown(f"**Total Orders Analyzed: {len(df):,}** | Late Delivery Rate: {late_rate:.1%}"))

    # Status
    outputs.append(gr.Markdown(f"**{status_msg}**"))

    # Sample data
    outputs.append(gr.Dataframe(df.head(10), label="Sample Orders (First 10 Rows)"))

    # Key numerical stats
    stats = df[['time_taken', 'distance', 'age', 'ratings', 'multiple_deliveries']].describe().round(2)
    outputs.append(gr.Dataframe(stats, label="Descriptive Statistics"))

    # Top cities by late deliveries
    city_late = df.groupby('city_name')['Is_Late'].mean().sort_values(ascending=False).head(10)
    outputs.append(gr.Dataframe(city_late.reset_index().rename(columns={'Is_Late': 'Late Probability'}), 
                                label="Top 10 Cities with Highest Late Delivery Rate"))

    # Correlation info 
    outputs.append(gr.Markdown(f"**Distance vs Delivery Time Correlation: {corr:.3f}**"))

    # === Visualizations ===

    # 1. Delivery Time Distribution
    fig1, ax = plt.subplots(figsize=(10, 6))
    sns.histplot(df['time_taken'], kde=True, bins=30, color='skyblue', ax=ax)
    ax.axvline(45, color='red', linestyle='--', linewidth=2, label='Late Threshold (45 min)')
    ax.set_title('Distribution of Delivery Time (minutes)', fontsize=14)
    ax.legend()
    outputs.append(gr.Plot(fig1))

    # 2. Top Cities Late Delivery (Plotly Bar)
    fig2 = px.bar(city_late.reset_index(), 
                  x='city_name', y='Is_Late',
                  title='Top 10 Cities by Late Delivery Probability',
                  labels={'Is_Late': 'Late Probability', 'city_name': 'City'},
                  color='Is_Late', color_continuous_scale='Reds')
    outputs.append(gr.Plot(fig2))

    # 3. Distance vs Time Taken (Interactive Scatter)
    sample_df = df.sample(min(5000, len(df)), random_state=42)
    fig3 = px.scatter(sample_df, x='distance', y='time_taken',
                      color='traffic', size='multiple_deliveries',
                      hover_data=['weather', 'city_name'],
                      title=f'Delivery Time vs Distance (Correlation = {corr:.3f})')
    fig3.add_hline(y=45, line_dash="dash", line_color="red", annotation_text="Late Threshold")
    outputs.append(gr.Plot(fig3))

    # 4. Delivery Time by Weather
    fig4 = px.box(df, x='weather', y='time_taken', color='weather',
                  title='Delivery Time by Weather Conditions')
    outputs.append(gr.Plot(fig4))

    # 5. Order Type Distribution
    fig5 = px.pie(df['type_of_order'].value_counts(), 
                  names=df['type_of_order'].value_counts().index,
                  title='Distribution of Order Types')
    outputs.append(gr.Plot(fig5))

    # 6. Multiple Deliveries Impact
    fig6 = px.violin(df, x='multiple_deliveries', y='time_taken', color='festival',
                     box=True, title='Impact of Multiple Deliveries & Festivals on Delivery Time')
    outputs.append(gr.Plot(fig6))

    return outputs


# === Gradio Interface ===
with gr.Blocks(title="Swiggy Delivery - Feature 2", theme=gr.themes.Soft()) as demo:
    gr.Markdown("# Feature 2: End-to-End Data Handling & Visualization")
    gr.Markdown("""
    Comprehensive exploratory data analysis with advanced visualizations.
    
    Uses **pandas** for cleaning, **matplotlib/seaborn** for static plots, and **Plotly** for interactive charts.
    """)

    with gr.Row():
        btn_run = gr.Button("Run Full Visualization Analysis", variant="primary", size="lg")
        btn_reload = gr.Button("Reload & Reprocess Data", variant="secondary")

    # Output components
    output_components = [
        gr.Markdown(),          # Header
        gr.Markdown(),          # Summary
        gr.Markdown(),          # Status
        gr.Dataframe(),         # Sample data
        gr.Dataframe(),         # Stats
        gr.Dataframe(),         # Late cities table
        gr.Markdown(),          # Correlation
        gr.Plot(),              # Time distribution
        gr.Plot(),              # Late cities bar
        gr.Plot(),              # Scatter
        gr.Plot(),              # Weather box
        gr.Plot(),              # Pie
        gr.Plot()               # Violin
    ]

    btn_run.click(fn=run_visualization_analysis, outputs=output_components)
    
    btn_reload.click(
        fn=lambda: load_and_clean_data(force_reload=True),
        outputs=gr.Markdown(value="Data reprocessed from raw CSV!")
    )

    gr.Markdown("---")
    gr.Markdown("**Tip**: Click 'Reload & Reprocess Data' if you updated the CSV file.")

demo.launch()