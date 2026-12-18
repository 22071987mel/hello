from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import pandas as pd
import requests
import seaborn as sns


api_url = "https://meteometrics.rlopez.org/clean-historical-data/MAD"
output_dir = Path(__file__).resolve().parent / "output"
month_names = {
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

try:
    response = requests.get(api_url, timeout=30)
    response.raise_for_status()
    df = pd.json_normalize(response.json())

    required_columns = {
        "year",
        "month",
        "metrics.temperature.max",
        "metrics.temperature.avg",
        "metrics.precipitation.avg",
        "metrics.uv_index_max",
    }
    missing_columns = required_columns.difference(df.columns)
    if missing_columns:
        raise ValueError(f"Faltan columnas requeridas: {', '.join(sorted(missing_columns))}")
    if df.empty:
        raise ValueError("La API no devolvió datos.")

    df["month_name"] = df["month"].map(month_names)
    if df["month_name"].isna().any():
        raise ValueError("La API devolvió uno o más números de mes no válidos.")

    output_dir.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid")

    august = df.loc[df["month"] == 8].sort_values("year").copy()
    if august.empty:
        raise ValueError("No hay datos disponibles para el mes de agosto.")
    august["year_text"] = august["year"].astype(str)

    fig, ax = plt.subplots(figsize=(10, 6))
    sns.lineplot(
        data=august,
        x="year",
        y="metrics.temperature.max",
        color="red",
        marker="o",
        ax=ax,
    )
    ax.set(
        title="Temperatura máxima en Agosto por año",
        xlabel="Año",
        ylabel="Temperatura máxima (°C)",
    )
    fig.tight_layout()
    fig.savefig(output_dir / "temperatura_maxima_agosto.png", dpi=300)
    plt.close(fig)

    fig, ax_temp = plt.subplots(figsize=(11, 6))
    sns.barplot(
        data=august,
        x="year_text",
        y="metrics.temperature.avg",
        color="steelblue",
        ax=ax_temp,
    )
    ax_precipitation = ax_temp.twinx()
    ax_precipitation.plot(
        range(len(august)),
        august["metrics.precipitation.avg"],
        color="darkorange",
        marker="o",
        linewidth=2,
    )
    ax_temp.set(
        title="Climograma de Agosto: temperatura y precipitación media",
        xlabel="Año",
        ylabel="Temperatura media (°C)",
    )
    ax_precipitation.set_ylabel("Precipitación media (mm)")
    ax_temp.set_xticks(range(len(august)))
    ax_temp.set_xticklabels(august["year_text"], rotation=45)
    ax_temp.legend(
        handles=[
            Patch(facecolor="steelblue", label="Temperatura media"),
            Line2D(
                [0],
                [0],
                color="darkorange",
                marker="o",
                label="Precipitación media",
            ),
        ],
        loc="upper left",
    )
    fig.tight_layout()
    fig.savefig(output_dir / "climograma_agosto.png", dpi=300)
    plt.close(fig)

    heatmap_data = df.pivot(
        index="year",
        columns="month_name",
        values="metrics.temperature.avg",
    ).reindex(columns=list(month_names.values()))
    fig, ax = plt.subplots(figsize=(13, 8))
    sns.heatmap(
        heatmap_data,
        cmap="YlOrRd",
        annot=True,
        fmt=".1f",
        linewidths=0.5,
        cbar_kws={"label": "Temperatura media (°C)"},
        ax=ax,
    )
    ax.set(
        title="Densidad de calor y evolución de la temperatura media",
        xlabel="Mes",
        ylabel="Año",
    )
    fig.tight_layout()
    fig.savefig(output_dir / "mapa_calor_temperatura.png", dpi=300)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(11, 7))
    sns.scatterplot(
        data=df,
        x="metrics.temperature.max",
        y="metrics.uv_index_max",
        hue="month_name",
        hue_order=list(month_names.values()),
        palette="husl",
        s=70,
        alpha=0.8,
        ax=ax,
    )
    ax.set(
        title="Temperatura máxima mensual frente al índice UV máximo mensual",
        xlabel="Temperatura máxima mensual (°C)",
        ylabel="Índice UV máximo mensual",
    )
    ax.legend(title="Mes", bbox_to_anchor=(1.02, 1), loc="upper left")
    fig.tight_layout()
    fig.savefig(output_dir / "temperatura_vs_indice_uv.png", dpi=300)
    plt.close(fig)

    print(f"Las cuatro gráficas se crearon correctamente en: {output_dir}")
except Exception as error:
    print(f"Error al crear las gráficas: {error}")
    raise
