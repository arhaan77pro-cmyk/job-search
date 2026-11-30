from huggingface_hub import HfApi

api = HfApi()
user = api.whoami()["name"]
repo = f"{user}/job-search"
api.create_repo(repo, repo_type="space", space_sdk="docker", exist_ok=True)
api.upload_folder(
    folder_path=".", repo_id=repo, repo_type="space",
    ignore_patterns=["venv/**", ".git/**", "data/postings.csv", "__pycache__/**",
                     "*.pyc", "profile.json", ".env", "results*.txt"],
)
print(f"Done: https://huggingface.co/spaces/{repo}")