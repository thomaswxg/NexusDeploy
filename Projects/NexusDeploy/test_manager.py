import os
import unittest

if os.environ.get("NEXUS_RUN_LIVE_TESTS") != "1":
    if __name__ == "__main__":
        print("跳过真实任务测试；如确需运行请设置 NEXUS_RUN_LIVE_TESTS=1")
        raise SystemExit(0)
    raise unittest.SkipTest("真实任务测试默认禁用")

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
