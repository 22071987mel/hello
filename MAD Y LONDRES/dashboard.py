import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st
from plotly.subplots import make_subplots


CITY_URLS = {
    "Madrid": "https://meteometrics.rlopez.org/clean-historical-data/MAD",
    "Londres": "https://meteometrics.rlopez.org/clean-historical-data/LON",
}
CITY_COLORS = {"Madrid": "#d62728", "Londres": "#1f77b4"}
BAND_COLORS = {"Madrid": "rgba(214, 39, 40, 0.18)", "Londres": "rgba(31, 119, 180, 0.18)"}
MONTH_NAMES = {
    1: "Enero",
    2: "Febrero",
    3: "Marzo",
    4: "Abril",
    5: "Mayo",
    6: "Junio",
    7: "Julio",
    8: "Agosto",
    9: "Septiembre",
    10: "Octubre",
    11: "Noviembre",
    12: "Diciembre",
}


@st.cache_data(ttl=3600)
def load_city_data():
    """Descarga, normaliza y unifica los datos meteorológicos de ambas ciudades."""
    dataframes = []
    for city, url in CITY_URLS.items():
        response = requests.get(url, timeout=30)
        response.raise_for_status()
        city_df = pd.json_normalize(response.json())
        city_df["city"] = city
        dataframes.append(city_df)

    df = pd.concat(dataframes, ignore_index=True)
    required_columns = {
        "year",
        "month",
        "metrics.temperature.max",
        "metrics.temperature.avg",
        "metrics.temperature.min",
        "metrics.temperature.unit",
        "metrics.precipitation.avg",
        "metrics.precipitation.unit",
        "metrics.uv_index_max",
    }
    missing_columns = required_columns.difference(df.columns)
    if missing_columns:
        raise ValueError(f"Faltan columnas requeridas: {', '.join(sorted(missing_columns))}")
    if df.empty:
        raise ValueError("La API no devolvió datos.")

    # Homogeneiza las unidades antes de comparar las ciudades.
    temperature_columns = [
        "metrics.temperature.max",
        "metrics.temperature.avg",
        "metrics.temperature.min",
    ]
    fahrenheit = df["metrics.temperature.unit"] == "F"
    df.loc[fahrenheit, temperature_columns] = (
        df.loc[fahrenheit, temperature_columns] - 32
    ) * 5 / 9
    df.loc[fahrenheit, "metrics.temperature.unit"] = "C"

    inches = df["metrics.precipitation.unit"] == "inches"
    df.loc[inches, "metrics.precipitation.avg"] *= 25.4
    df.loc[inches, "metrics.precipitation.unit"] = "mm"

    df["year"] = pd.to_numeric(df["year"], errors="raise")
    df["month"] = pd.to_numeric(df["month"], errors="raise")
    df["month_name"] = df["month"].map(MONTH_NAMES)
    if df["month_name"].isna().any():
        raise ValueError("La API devolvió uno o más meses no válidos.")
    df["date"] = pd.to_datetime(df[["year", "month"]].assign(day=1), errors="raise")
    df["thermal_range"] = (
        df["metrics.temperature.max"] - df["metrics.temperature.min"]
    )
    return df


st.set_page_config(page_title="Clima: Madrid y Londres", layout="wide")
st.title("Comparativa climática: Madrid y Londres")
st.caption("Temperaturas en °C y precipitación en mm. Los datos se presentan por mes.")

try:
    df_total = load_city_data()
except (requests.exceptions.RequestException, ValueError, KeyError) as error:
    st.error(f"No se pudieron cargar o procesar los datos meteorológicos: {error}")
    st.stop()

# Muestra primero el dato más reciente disponible para cada ciudad.
st.subheader("Resumen instantáneo")
latest = (
    df_total.sort_values(["year", "month"])
    .groupby("city", group_keys=False)
    .tail(1)
    .set_index("city")
)
if latest.empty:
    st.warning("No hay datos disponibles para mostrar.")
    st.stop()

city_columns = st.columns(len(CITY_URLS))
for city_column, city in zip(city_columns, CITY_URLS):
    if city not in latest.index:
        with city_column:
            st.warning(f"No hay datos disponibles para {city}.")
        continue

    row = latest.loc[city]
    with city_column:
        st.markdown(f"### {city}")
        st.caption(f"Último dato: {MONTH_NAMES[int(row['month'])]} {int(row['year'])}")
        metric_columns = st.columns(2)
        metric_columns[0].metric(
            "Temperatura media",
            f"{row['metrics.temperature.avg']:.1f} °C",
        )
        metric_columns[1].metric(
            "Temperatura máxima",
            f"{row['metrics.temperature.max']:.1f} °C",
        )
        metric_columns[0].metric(
            "Temperatura mínima",
            f"{row['metrics.temperature.min']:.1f} °C",
        )
        metric_columns[1].metric(
            "Precipitación media",
            f"{row['metrics.precipitation.avg']:.1f} mm",
        )

# Prepara el perfil climatológico medio por mes para el radar.
monthly_profile = (
    df_total.groupby(["city", "month"], as_index=False)
    .agg(
        mean_temperature=("metrics.temperature.avg", "mean"),
        mean_precipitation=("metrics.precipitation.avg", "mean"),
    )
    .sort_values("month")
)
monthly_profile["month_name"] = monthly_profile["month"].map(MONTH_NAMES)

st.subheader("Evolución de temperaturas")
evolution = go.Figure()
for city, color in CITY_COLORS.items():
    city_data = df_total.loc[df_total["city"] == city].sort_values("date")
    if city_data.empty:
        continue

    # La banda rellena el espacio entre las trazas de temperatura mínima y máxima.
    evolution.add_trace(
        go.Scatter(
            x=city_data["date"],
            y=city_data["metrics.temperature.min"],
            mode="lines",
            line={"width": 0, "color": color},
            showlegend=False,
            legendgroup=city,
            hovertemplate="%{x|%B %Y}<br>Mínima: %{y:.1f} °C<extra>" + city + "</extra>",
        )
    )
    evolution.add_trace(
        go.Scatter(
            x=city_data["date"],
            y=city_data["metrics.temperature.max"],
            mode="lines",
            line={"width": 0, "color": color},
            fill="tonexty",
            fillcolor=BAND_COLORS[city],
            name=f"{city}: rango mín.-máx.",
            legendgroup=city,
            hovertemplate="%{x|%B %Y}<br>Máxima: %{y:.1f} °C<extra>" + city + "</extra>",
        )
    )
    evolution.add_trace(
        go.Scatter(
            x=city_data["date"],
            y=city_data["metrics.temperature.avg"],
            mode="lines",
            line={"color": color, "width": 2},
            name=f"{city}: media",
            legendgroup=city,
            hovertemplate="%{x|%B %Y}<br>Media: %{y:.1f} °C<extra>" + city + "</extra>",
        )
    )

evolution.update_layout(
    title="Temperaturas máximas, medias y mínimas a lo largo del tiempo",
    xaxis_title="Fecha",
    yaxis_title="Temperatura (°C)",
    hovermode="x unified",
    legend_title="Ciudad y rango",
)
st.plotly_chart(evolution, width="stretch")

period_summary = df_total.groupby("city").agg(
    mean_temperature=("metrics.temperature.avg", "mean"),
    mean_range=("thermal_range", "mean"),
)
if {"Madrid", "Londres"}.issubset(period_summary.index):
    warmer_city = period_summary["mean_temperature"].idxmax()
    wider_range_city = period_summary["mean_range"].idxmax()
    st.markdown(
        "**Interpretación:** La línea representa la temperatura media mensual y "
        "la banda, el intervalo entre la mínima y la máxima. En el período disponible, "
        f"{warmer_city} tiene la mayor temperatura media general "
        f"({period_summary.loc[warmer_city, 'mean_temperature']:.1f} °C); "
        f"{wider_range_city} presenta la mayor oscilación térmica media "
        f"({period_summary.loc[wider_range_city, 'mean_range']:.1f} °C)."
    )

st.subheader("Perfil climático anual: gráfico de radar")
radar = make_subplots(
    rows=1,
    cols=2,
    specs=[[{"type": "polar"}, {"type": "polar"}]],
    subplot_titles=("Temperatura media (°C)", "Precipitación media (mm)"),
)
for city, color in CITY_COLORS.items():
    city_profile = monthly_profile.loc[monthly_profile["city"] == city]
    months = city_profile["month_name"].tolist()
    radar.add_trace(
        go.Scatterpolar(
            r=city_profile["mean_temperature"],
            theta=months,
            mode="lines+markers",
            fill="toself",
            name=city,
            line={"color": color},
            legendgroup=city,
        ),
        row=1,
        col=1,
    )
    radar.add_trace(
        go.Scatterpolar(
            r=city_profile["mean_precipitation"],
            theta=months,
            mode="lines+markers",
            fill="toself",
            name=city,
            line={"color": color},
            legendgroup=city,
            showlegend=False,
        ),
        row=1,
        col=2,
    )

radar.update_layout(
    title="Comparación de los promedios mensuales de ambas ciudades",
    height=600,
    legend_title="Ciudad",
    polar={"radialaxis": {"title": "°C"}},
    polar2={"radialaxis": {"title": "mm"}},
)
st.plotly_chart(radar, width="stretch")

warmest_months = monthly_profile.loc[
    monthly_profile.groupby("city")["mean_temperature"].idxmax()
]
wettest_months = monthly_profile.loc[
    monthly_profile.groupby("city")["mean_precipitation"].idxmax()
]
interpretations = []
for city in CITY_URLS:
    warmest = warmest_months.loc[warmest_months["city"] == city]
    wettest = wettest_months.loc[wettest_months["city"] == city]
    if not warmest.empty and not wettest.empty:
        interpretations.append(
            f"**{city}:** el mes más cálido es {warmest.iloc[0]['month_name']} "
            f"({warmest.iloc[0]['mean_temperature']:.1f} °C de media), y el más "
            f"lluvioso es {wettest.iloc[0]['month_name']} "
            f"({wettest.iloc[0]['mean_precipitation']:.1f} mm de media)."
        )
st.markdown(
    "**Interpretación:** Los dos radares comparan el ciclo mensual promedio; "
    "se muestran por separado porque temperatura y precipitación usan unidades distintas. "
    + " ".join(interpretations)
)
