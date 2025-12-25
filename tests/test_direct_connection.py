import redis

# Test direct connection
client = redis.Redis(host='localhost', port=6379, decode_responses=True)

print("PING:", client.ping())
print("\nModules loaded:")
modules = client.execute_command("MODULE", "LIST")
for i in range(0, len(modules), 2):
    print(f"  - {modules[i][1]}: version {modules[i][3]}")

print("\nTrying FT.CREATE directly:")
try:
    client.execute_command("FT.DROPINDEX", "test_direct", "DD")
except:
    pass

try:
    result = client.execute_command(
        "FT.CREATE", "test_direct",
        "ON", "JSON",
        "PREFIX", "1", "test:",
        "SCHEMA",
        "$.name", "AS", "name", "TEXT"
    )
    print(f"Success: {result}")
except Exception as e:
    print(f"Error: {e}")

client.close()
