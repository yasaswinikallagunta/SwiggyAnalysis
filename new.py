# """
# Swiggy Delivery Insights Dashboard
# End-to-end cleaned + engineered + interactive version
# """

# import os
# import logging
# import pandas as pd
# import numpy as np
# import gradio as gr
# import plotly.express as px

# from pathlib import Path
# from datetime import datetime

# # -------------------------------------------------------------------
# # SETTINGS + PATHS
# # -------------------------------------------------------------------

# RAW_CSV_PATH = "swiggy.csv"
# CLEANED_XLSX = "cleaned_swiggy_data.xlsx"        # optional backup
# CACHE_PARQUET = "cleaned_swiggy_data.parquet"

# logging.basicConfig(
#     level=logging.INFO,
#     format="[%(levelname)s] %(message)s"
# )


# # -------------------------------------------------------------------
# # UTILITIES
# # -------------------------------------------------------------------

# REQUIRED_COLS = [
#     "time_taken",
#     "distance",
#     "weather",
#     "traffic",
#     "city_name",
#     "type_of_order",
#     "multiple_deliveries",
#     "order_date",
#     "Is_Late"
# ]


# def validate_schema(df: pd.DataFrame):
#     missing = [c for c in REQUIRED_COLS if c not in df.columns]
#     if missing:
#         raise gr.Error(f"Dataset missing required columns: {missing}")


# def safe_numeric(df, cols):
#     for c in cols:
#         if c in df.columns:
#             df[c] = pd.to_numeric(df[c], errors="coerce")
#     return df


# # -------------------------------------------------------------------
# # DATA LOADING + CLEANING + CACHING
# # -------------------------------------------------------------------

# def load_dataset(force_reload=False):
#     """
#     Preferred priority:
#         1. Parquet cache
#         2. Raw CSV
#         3. Existing cleaned Excel
#     """

#     if Path(CACHE_PARQUET).exists() and not force_reload:
#         logging.info("Loading cached parquet (fast)…")
#         return pd.read_parquet(CACHE_PARQUET)

#     logging.info("Cache not used — reading fresh data…")

#     if Path(RAW_CSV_PATH).exists():
#         logging.info("Reading raw CSV…")
#         df = pd.read_csv(RAW_CSV_PATH)
#     elif Path(CLEANED_XLSX).exists():
#         logging.info("Reading fallback Excel…")
#         df = pd.read_excel(CLEANED_XLSX)
#     else:
#         raise gr.Error(
#             "No dataset found. Expected:\n"
#             f"- {RAW_CSV_PATH} OR\n- {CLEANED_XLSX}"
#         )

#     # -------------------------------
#     # BASIC CLEANING
#     # -------------------------------
#     df.columns = df.columns.str.strip()

#     df = safe_numeric(
#         df,
#         [
#             "time_taken", "distance", "ratings",
#             "multiple_deliveries", "pickup_time_minutes",
#             "order_time_hour"
#         ],
#     )

#     df["order_date"] = pd.to_datetime(df.get("order_date"), errors="coerce")

#     # drop impossible values
#     df = df[
#         (df["time_taken"].between(5, 240)) &
#         (df["distance"].between(0.2, 50))
#     ]

#     # fill categorical
#     for c in ["weather", "traffic", "festival", "city_name", "type_of_order"]:
#         if c in df.columns:
#             df[c] = df[c].fillna("Unknown").astype(str).str.strip()

#     # numeric medians
#     for c in ["ratings", "multiple_deliveries"]:
#         if c in df.columns:
#             df[c] = df[c].fillna(df[c].median())

#     # ensure schema present
#     validate_schema(df)

#     # -------------------------------
#     # FEATURE ENGINEERING
#     # -------------------------------

#     # delivery speed (km/min)
#     df["delivery_speed"] = np.where(
#         df["time_taken"] > 0,
#         df["distance"] / df["time_taken"],
#         np.nan
#     )

#     # rush hour
#     df["rush_hour"] = df["order_time_hour"].isin(
#         list(range(7, 10)) + list(range(18, 23))
#     ).astype(int)

#     # traffic numeric
#     traffic_map = {"Low": 1, "Medium": 2, "High": 3, "Jam": 4}
#     df["traffic_level"] = df["traffic"].map(traffic_map).fillna(0)

#     # distance buckets
#     bins = [0, 2, 5, 10, 20, 100]
#     labels = ["0–2km", "2–5km", "5–10km", "10–20km", "20km+"]
#     df["distance_bucket"] = pd.cut(df["distance"], bins=bins, labels=labels)

#     # simplified weather
#     def group_weather(w):
#         w = str(w).lower()
#         if "rain" in w: return "Rain"
#         if "storm" in w: return "Storm"
#         if "fog" in w: return "Fog"
#         if "sun" in w or "clear" in w: return "Clear"
#         return "Other"

#     df["weather_group"] = df["weather"].apply(group_weather)

#     # weekend
#     if "order_date" in df.columns:
#         df["is_weekend"] = df["order_date"].dt.dayofweek.isin([5, 6]).astype(int)

#     # persist cache
#     df.to_parquet(CACHE_PARQUET, index=False)
#     logging.info(f"Cached cleaned dataset → {CACHE_PARQUET}")

#     return df


# # -------------------------------------------------------------------
# # ANALYSIS HELPERS
# # -------------------------------------------------------------------

# def filtered(df, city, traffic, weather, dates):
#     result = df.copy()

#     if city != "All":
#         result = result[result["city_name"] == city]

#     if traffic != "All":
#         result = result[result["traffic"] == traffic]

#     if weather != "All":
#         result = result[result["weather_group"] == weather]

#     if dates is not None and "order_date" in result.columns:
#         start, end = dates
#         result = result[
#             (result["order_date"] >= start) &
#             (result["order_date"] <= end)
#         ]

#     return result


# def overview_cards(df):
#     return {
#         "Total Orders": len(df),
#         "Late Rate": f"{df['Is_Late'].mean():.1%}",
#         "Avg Time (min)": f"{df['time_taken'].mean():.1f}",
#         "Avg Distance (km)": f"{df['distance'].mean():.2f}",
#     }


# # -------------------------------------------------------------------
# # PLOTS
# # -------------------------------------------------------------------

# def plot_delivery_time(df):
#     return px.histogram(
#         df,
#         x="time_taken",
#         nbins=30,
#         title="Distribution of Delivery Time (minutes)"
#     )


# def plot_late_by_city(df):
#     tbl = (
#         df.groupby("city_name")["Is_Late"]
#         .mean()
#         .sort_values(ascending=False)
#         .head(12)
#         .reset_index()
#     )
#     return px.bar(
#         tbl,
#         x="city_name",
#         y="Is_Late",
#         title="Cities with Highest Late Delivery Rate",
#         labels={"Is_Late": "Late probability"}
#     )


# def plot_distance_vs_time(df):
#     return px.scatter(
#         df.sample(min(len(df), 4000), random_state=42),
#         x="distance",
#         y="time_taken",
#         color="traffic",
#         title="Distance vs Time Taken (sampled)"
#     )


# def plot_weather_effect(df):
#     tbl = (
#         df.groupby("weather_group")["time_taken"]
#         .mean()
#         .reset_index()
#     )
#     return px.bar(
#         tbl,
#         x="weather_group",
#         y="time_taken",
#         title="Average Delivery Time by Weather"
#     )


# def plot_distance_bucket(df):
#     tbl = (
#         df.groupby("distance_bucket")["Is_Late"]
#         .mean()
#         .reset_index()
#     )
#     return px.bar(
#         tbl,
#         x="distance_bucket",
#         y="Is_Late",
#         title="Late Rate by Distance Bucket"
#     )


# # -------------------------------------------------------------------
# # UI
# # -------------------------------------------------------------------

# df_global = load_dataset()

# cities = ["All"] + sorted(df_global["city_name"].dropna().unique().tolist())
# traffic_opts = ["All"] + sorted(df_global["traffic"].dropna().unique().tolist())
# weather_opts = ["All"] + sorted(df_global["weather_group"].dropna().unique().tolist())

# with gr.Blocks(title="Swiggy Delivery Insights — Improved") as app:

#     gr.Markdown("# 🍛 Swiggy Delivery Insights Dashboard (Improved)")
#     gr.Markdown(
#         "Interactive dashboard with filters, engineered features, caching, "
#         "and more reliable analytics."
#     )

#     with gr.Row():
#         city = gr.Dropdown(label="City", choices=cities, value="All")
#         traffic = gr.Dropdown(label="Traffic", choices=traffic_opts, value="All")
#         weather = gr.Dropdown(label="Weather", choices=weather_opts, value="All")
#         dates = gr.DateRange(label="Date Range")

#     cards = gr.JSON(label="Key Metrics", value={})

#     with gr.Tab("Overview"):
#         p1 = gr.Plot()
#         p2 = gr.Plot()

#     with gr.Tab("Logistics"):
#         p3 = gr.Plot()
#         p4 = gr.Plot()

#     def update(city, traffic, weather, dates):
#         dff = filtered(df_global, city, traffic, weather, dates)

#         return (
#             overview_cards(dff),
#             plot_delivery_time(dff),
#             plot_late_by_city(dff),
#             plot_distance_vs_time(dff),
#             plot_weather_effect(dff),
#         )

#     # connect
#     inputs = [city, traffic, weather, dates]
#     outputs = [cards, p1, p2, p3, p4]

#     for c in inputs:
#         c.change(fn=update, inputs=inputs, outputs=outputs)

#     # initial render
#     app.load(fn=update, inputs=inputs, outputs=outputs)

# app.launch()

import os
import pandas as pd
import numpy as np
import gradio as gr
import logging

logging.basicConfig(level=logging.INFO, format="[%(levelname)s] %(message)s")

DATA_EXCEL = "cleaned_swiggy_data.xlsx"
CACHE_FILE = "cleaned_swiggy_data.parquet"


# ----------------------------------------------------
# LOAD DATA
# ----------------------------------------------------
def load_data():
    """
    Load dataset with caching & fallbacks.
    """
    if os.path.exists(CACHE_FILE):
        logging.info("Cache found — loading Parquet…")
        df = pd.read_parquet(CACHE_FILE)
        return df

    logging.info("Cache not used — reading fresh data…")

    if not os.path.exists(DATA_EXCEL):
        raise FileNotFoundError(f"❌ {DATA_EXCEL} not found in working directory")

    logging.info("Reading fallback Excel…")
    df = pd.read_excel(DATA_EXCEL)

    # Standard cleanup
    df.columns = df.columns.str.strip().str.lower().str.replace(" ", "_")

    # Required column checks (adjust if needed)
    required_cols = ["order_date", "restaurant_name", "order_value"]

    missing_cols = [c for c in required_cols if c not in df.columns]
    if missing_cols:
        raise ValueError(f"❌ Missing required columns: {missing_cols}")

    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")

    # Handle numeric conversions
    if "order_value" in df.columns:
        df["order_value"] = pd.to_numeric(df["order_value"], errors="coerce")

    # Drop fully invalid rows
    df = df.dropna(subset=["order_date", "order_value"])

    # Cache
    df.to_parquet(CACHE_FILE)
    logging.info(f"Cached cleaned dataset → {CACHE_FILE}")

    return df


df_global = load_data()


# ----------------------------------------------------
# FILTER LOGIC
# ----------------------------------------------------
def filter_data(start_date, end_date, restaurant):
    df = df_global.copy()

    if start_date:
        df = df[df["order_date"] >= pd.to_datetime(start_date)]
    if end_date:
        df = df[df["order_date"] <= pd.to_datetime(end_date)]

    if restaurant and restaurant != "All":
        df = df[df["restaurant_name"] == restaurant]

    return df


# ----------------------------------------------------
# METRICS + STATS
# ----------------------------------------------------
def compute_summary(df):
    if df.empty:
        return {
            "Total Orders": 0,
            "Total Revenue": 0,
            "Avg Order Value": 0,
            "Restaurants": 0,
        }

    return {
        "Total Orders": len(df),
        "Total Revenue": round(df["order_value"].sum(), 2),
        "Avg Order Value": round(df["order_value"].mean(), 2),
        "Restaurants": df["restaurant_name"].nunique(),
    }


# ----------------------------------------------------
# MAIN PIPELINE CALLBACK
# ----------------------------------------------------
def dashboard(start_date, end_date, restaurant):
    df = filter_data(start_date, end_date, restaurant)
    summary = compute_summary(df)

    table = df.head(20)

    return (
        summary["Total Orders"],
        summary["Total Revenue"],
        summary["Avg Order Value"],
        summary["Restaurants"],
        table,
    )


# ----------------------------------------------------
# BUILD GRADIO UI
# ----------------------------------------------------
restaurants = ["All"] + sorted(df_global["restaurant_name"].dropna().unique().tolist())

with gr.Blocks(title="Swiggy Delivery Dashboard") as app:
    gr.Markdown(
        """
    # 🛵 Swiggy Delivery Analytics  
    Filter and explore delivery performance.
    """
    )

    with gr.Row():
        start_date = gr.Date(label="Start Date")
        end_date = gr.Date(label="End Date")
        restaurant = gr.Dropdown(
            label="Restaurant",
            choices=restaurants,
            value="All",
        )

    with gr.Row():
        total_orders = gr.Number(label="Total Orders")
        total_revenue = gr.Number(label="Total Revenue")
        avg_order_value = gr.Number(label="Average Order Value")
        unique_restaurants = gr.Number(label="Restaurants Count")

    output_table = gr.Dataframe(label="Filtered Orders", wrap=True)

    run_btn = gr.Button("Run Analysis")

    run_btn.click(
        fn=dashboard,
        inputs=[start_date, end_date, restaurant],
        outputs=[total_orders, total_revenue, avg_order_value, unique_restaurants, output_table],
    )

app.launch()
