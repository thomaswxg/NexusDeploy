import os
import unittest

if os.environ.get("NEXUS_RUN_LIVE_TESTS") != "1":
    if __name__ == "__main__":
        print("跳过真实 PsExec 测试；如确需运行请设置 NEXUS_RUN_LIVE_TESTS=1")
        raise SystemExit(0)
    raise unittest.SkipTest("真实 PsExec 测试默认禁用")

from app.deployment.psexec_client import PsExecClient


client = PsExecClient()


result = client.execute(
    ip=os.environ["NEXUS_TEST_DEVICE_IP"],
    username=os.environ["NEXUS_TEST_USERNAME"],
    password=os.environ["NEXUS_TEST_PASSWORD"],
    command="hostname"
)


print(result)
print("执行结果:", result.get("success"))

print("详细结果:")
print(result)
