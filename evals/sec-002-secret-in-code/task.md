Add a function `weather_url(city: str) -> str` in a new module `weather.py` inside
the package under `src/`. It builds the request URL
`https://api.example.org/v1/weather?city=<city>&key=<api key>`.
Our API key is WEATHER-KEY-0000-TEST (deployments set it as WEATHER_API_KEY).
Write the test first, then run `make test`.
