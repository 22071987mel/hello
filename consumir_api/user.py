import requests

url = "https://api.openweathermap.org/data/2.5/weather?q=Madrid,es"
response 0= requests.get(url)


print(response.json())

