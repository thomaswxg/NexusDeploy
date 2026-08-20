from app.deployment.manager import DeploymentManager


manager = DeploymentManager(
    max_workers=3
)


task_ids = [
    11,
    12,
    13
]


futures = manager.submit_tasks(
    task_ids
)


for f in futures:

    print(
        "任务结果:",
        f.result()
    )


manager.shutdown()