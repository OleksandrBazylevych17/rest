from locust import HttpUser, between, task


class BooksApiUser(HttpUser):
    wait_time = between(1, 3)
    token: str | None = None

    def on_start(self) -> None:
        response = self.client.post(
            "/auth/token",
            data={"username": "admin", "password": "password"},
            name="/auth/token",
        )
        response.raise_for_status()
        self.token = response.json()["access_token"]

    @task
    def get_books(self) -> None:
        self.client.get(
            "/books",
            headers={"Authorization": f"Bearer {self.token}"},
            name="/books",
        )
