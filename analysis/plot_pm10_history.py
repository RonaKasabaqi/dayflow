import matplotlib.pyplot as plt
import pandas as pd

df = pd.read_csv("data/pm10_history.csv", parse_dates=["local_time"])
print(df.groupby("city")["pm10"].describe())

monthly = (
    df.set_index("local_time")
    .groupby("city")["pm10"]
    .resample("MS")
    .mean()
    .unstack(0)
)

ax = monthly.plot(figsize=(10, 4), marker="o")
ax.set_title("Monthly mean PM10, Kosovo cities (Open-Meteo model, 2 years)")
ax.set_ylabel("PM10 (µg/m³)")
ax.set_xlabel("Month")
ax.grid(alpha=0.3)
plt.tight_layout()
plt.savefig("docs/img/pm10_monthly.png", dpi=150)
print("saved docs/img/pm10_monthly.png")
