
import requests

url="http://127.0.0.1:5000/api/projects/add"

project={
    "title":"AI College Assistant",
    "category":"AI & ML",
    "description":"A chatbot that answers college-related questions.",
    "technology":["Python","Streamlit"]
}

try:
    response=requests.post(url,json=project)
    print("Status Code:",response.status_code)
    print("Response:",response.text)
except requests.exceptions.RequestException as e:
    print("Connection Error:",e)
