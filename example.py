import os
from tingfeng import Client

client = Client(os.environ["TF_BASE_URL"], os.environ["TF_API_KEY_ID"], os.environ["TF_API_SECRET"])
print(client.app()["app"]["id"])
