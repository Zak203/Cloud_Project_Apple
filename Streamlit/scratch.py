import pandas as pd
df = pd.DataFrame(columns=["event_time", "room"])
df["timestamp"] = pd.to_datetime(df["event_time"], errors="coerce")
print(df.dtypes)
print(df)
