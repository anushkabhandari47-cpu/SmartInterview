# locustfile for SmartInterview performance testing
from locust import HttpUser, task, between

class SmartInterviewUser(HttpUser):
    wait_time = between(1, 2)

    @task(2)
    def health(self):
        self.client.get("/api")

    @task(1)
    def interview(self):
        payload = {
            "question": "What is backpropagation?",
            "subject": "ML"
        }
        self.client.post("/interview", json=payload, name="/interview")
