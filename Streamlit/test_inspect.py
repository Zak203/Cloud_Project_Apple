import app
import inspect

functions = [
    app.get_bq_client,
    app.fetch_indoor,
    app.fetch_weather,
    app.fetch_rooms
]

for func in functions:
    print(f"Checking {func.__name__}...")
    try:
        source = inspect.getsource(func)
        print("OK")
    except Exception as e:
        print(f"Error in {func.__name__}: {e}")
