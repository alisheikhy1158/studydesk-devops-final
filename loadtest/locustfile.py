"""Simulated students: mostly reading their task list, sometimes adding and deleting."""
import os
import random
import re
import uuid

import requests
from locust import HttpUser, LoadTestShape, between, events, task

PASSWORD = "locust-pass"
ACCOUNTS = [f"load-{uuid.uuid4().hex[:8]}" for _ in range(10)]


@events.test_start.add_listener
def create_accounts(environment, **_):
    """Ten accounts with ten tasks each, so every run works on the same amount of data."""
    for name in ACCOUNTS:
        session = requests.Session()
        login = {"username": name, "password": PASSWORD}
        session.post(f"{environment.host}/register", data=login, timeout=30).raise_for_status()
        session.post(f"{environment.host}/login", data=login, timeout=30).raise_for_status()
        for n in range(10):
            session.post(f"{environment.host}/tasks", timeout=30,
                         data={"title": f"Task {n}", "course": "PDC"}).raise_for_status()


class Student(HttpUser):
    wait_time = between(0.5, 1.5)

    def on_start(self):
        self.client.post("/login", data={"username": random.choice(ACCOUNTS),
                                         "password": PASSWORD})

    @task(9)
    def view_tasks(self):
        self.client.get("/", name="View tasks")

    @task(1)
    def add_then_delete(self):
        title = f"Temp {uuid.uuid4().hex[:8]}"
        page = self.client.post("/tasks", data={"title": title}, name="Add task").text
        row = re.search(rf'data-title="{title}".*?/tasks/(\d+)/delete', page, re.S)
        if row:
            self.client.post(f"/tasks/{row.group(1)}/delete", name="Delete task")


if os.environ.get("STAGES"):
    class GradualLoad(LoadTestShape):
        """STAGES="10:60,40:60" means 10 users for 60 s, then 40 users for 60 s."""
        stages = [tuple(map(int, s.split(":"))) for s in os.environ["STAGES"].split(",")]

        def tick(self):
            elapsed = self.get_run_time()
            for users, seconds in self.stages:
                if elapsed < seconds:
                    return users, 5
                elapsed -= seconds
            return None
