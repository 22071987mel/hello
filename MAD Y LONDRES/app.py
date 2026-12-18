import requests
import pandas as pd

url_mad = "https://meteometrics.rlopez.org/clean-historical-data/MAD"
url_lon = "https://meteometrics.rlopez.org/clean-historical-data/LON"

try:
    # Descarga y aplana los datos meteorológicos de Madrid.
    response = requests.get(url_mad)
    response.raise_for_status()
    raw_data_madrid = response.json()
    df_madrid = pd.json_normalize(raw_data_madrid)
    df_madrid["city"] = "Madrid"

    # Descarga y aplana los datos meteorológicos de Londres.
    response = requests.get(url_lon)
    response.raise_for_status()
    raw_data_londres = response.json()
    df_londres = pd.json_normalize(raw_data_londres)
    df_londres["city"] = "Londres"

    # Combina ambas ciudades en un único dataframe.
    df_total = pd.concat([df_madrid, df_londres], ignore_index=True)

    # Convierte de Fahrenheit a Celsius únicamente las filas en Fahrenheit.
    columnas_temperatura = [
        "metrics.temperature.max",
        "metrics.temperature.avg",
        "metrics.temperature.min",
    ]
    temperatura_f = df_total["metrics.temperature.unit"] == "F"
    df_total.loc[temperatura_f, columnas_temperatura] = (
        df_total.loc[temperatura_f, columnas_temperatura] - 32
    ) * 5 / 9
    df_total.loc[temperatura_f, "metrics.temperature.unit"] = "C"

    # Convierte de pulgadas a milímetros únicamente la precipitación en inches.
    precipitacion_inches = df_total["metrics.precipitation.unit"] == "inches"
    df_total.loc[precipitacion_inches, "metrics.precipitation.avg"] = (
        df_total.loc[precipitacion_inches, "metrics.precipitation.avg"] * 25.4
    )
    df_total.loc[precipitacion_inches, "metrics.precipitation.unit"] = "mm"

    # Calcula la diferencia entre las temperaturas máxima y mínima.
    df_total["thermal_range"] = (
        df_total["metrics.temperature.max"] - df_total["metrics.temperature.min"]
    )

    # Ordena cronológicamente para acumular lluvia por ciudad y año.
    df_total["cumulative_rain_year"] = (
        df_total.sort_values(["city", "year", "month"])
        .groupby(["city", "year"])["metrics.precipitation.avg"]
        .cumsum()
    )

    # Divide la temperatura máxima por la precipitación media mensual.
    df_total["kpi.heat_stress_index"] = (
        df_total["metrics.temperature.max"] / df_total["metrics.precipitation.avg"]
    )

    # Estandariza la temperatura media usando la media y desviación de cada ciudad.
    temp_avg = df_total["metrics.temperature.avg"]
    city_mean = df_total.groupby("city")["metrics.temperature.avg"].transform("mean")
    city_std = df_total.groupby("city")["metrics.temperature.avg"].transform("std")
    df_total["kpi.temp_zscore"] = (temp_avg - city_mean) / city_std

    print(df_total)

except requests.exceptions.RequestException as e:
    print(f'Error en la petición: {e}')