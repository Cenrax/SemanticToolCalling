import redis

# Test connection on port 6380
client = redis.Redis(host='localhost', port=6380, decode_responses=True)

print("PING:", client.ping())
print("\nModules loaded:")
modules = client.execute_command("MODULE", "LIST")
for i in range(0, len(modules), 2):
    print(f"  - {modules[i][1]}: version {modules[i][3]}")

print("\nTrying FT.CREATE on port 6380:")
try:
    client.execute_command("FT.DROPINDEX", "test_6380", "DD")
except:
    pass

try:
    result = client.execute_command(
        "FT.CREATE", "test_6380",
        "ON", "JSON",
        "PREFIX", "1", "test:",
        "SCHEMA",
        "$.name", "AS", "name", "TEXT"
    )
    print(f"Success: {result}")
except Exception as e:
    print(f"Error: {e}")

client.close()
