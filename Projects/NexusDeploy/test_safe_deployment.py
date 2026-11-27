import unittest
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database.db import Base
from app.deployment.model import DeploymentTask
from app.deployment.service import reset_tasks_for_retry


class DeploymentRetryTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.session_factory = sessionmaker(
            bind=self.engine,
            autoflush=False,
            expire_on_commit=False,
        )
        session = self.session_factory()
        session.add_all(
            [
                DeploymentTask(
                    package_id=1,
                    device_id=1,
                    status="failed",
                ),
                DeploymentTask(
                    package_id=1,
                    device_id=2,
                    status="installing",
                ),
                DeploymentTask(
                    package_id=1,
                    device_id=3,
                    status="success",
                ),
            ]
        )
        session.commit()
        session.close()

    def test_retry_failed_and_interrupted_without_touching_success(self):
        with patch("app.deployment.service.SessionLocal", self.session_factory):
            count = reset_tasks_for_retry(
                [1, 2, 3],
                include_interrupted=True,
            )

        session = self.session_factory()
        try:
            tasks = {
                task.id: task
                for task in session.query(DeploymentTask).all()
            }
        finally:
            session.close()

        self.assertEqual(count, 2)
        self.assertEqual(tasks[1].status, "pending")
        self.assertEqual(tasks[2].status, "pending")
        self.assertEqual(tasks[3].status, "success")

    def test_active_status_is_ignored_without_interrupt_option(self):
        with patch("app.deployment.service.SessionLocal", self.session_factory):
            count = reset_tasks_for_retry([2])

        self.assertEqual(count, 0)


if __name__ == "__main__":
    unittest.main()
