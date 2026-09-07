from app.deployment.psexec_client import PsExecClient


client = PsExecClient()


result = client.execute(
    ip="192.168.116.128",
    username="administrator",
    password="Password09!",
    command="hostname"
)


print(result)
print("执行结果:", success)

print("详细结果:")
print(result)