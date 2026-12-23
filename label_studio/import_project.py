"""Create one local project or verify it again. Never submit annotations."""
import hashlib
import json
from pathlib import Path

import requests
from start import ACCOUNT, PASSWORD, URL

HERE = Path(__file__).resolve().parent
TITLE = "INV-CDIP development review"
MODEL = "rules-v2-refined_200"


def session():
    client = requests.Session()
    client.trust_env = False
    login = URL + "/user/login/"
    client.get(login, timeout=15).raise_for_status()
    client.headers.update({"Referer": login})
    response = client.post(login, data={"email": ACCOUNT, "password": PASSWORD.read_text().strip(),
                           "csrfmiddlewaretoken": client.cookies["csrftoken"]}, timeout=30)
    response.raise_for_status()
    client.headers["X-CSRFToken"] = client.cookies["csrftoken"]
    return client


def main():
    client = session()

    def api(path, payload=None):
        r = client.request("GET" if payload is None else "POST", URL+"/api/"+path,
                           json=payload, timeout=150)
        if not r.ok:
            raise RuntimeError(f"{path} returned {r.status_code}: {r.text[:500]}")
        return r.json()

    config = (HERE / "config.xml").read_text(encoding="utf8")
    tasks = json.loads((HERE / "tasks.json").read_bytes())
    projects = api("projects/?page_size=100")["results"]
    existing = [p for p in projects if p["title"] == TITLE]
    if len(existing) > 1:
        raise ValueError("Duplicate project titles")
    if existing:
        project = api(f"projects/{existing[0]['id']}/")
    else:
        project = api("projects/", dict(title=TITLE, label_config=config,
                      show_collab_predictions=True, model_version=MODEL, enable_empty_annotation=True))
    pid = project["id"]
    print("Project", pid, flush=True)
    storage = str(HERE.parent / "data/review-images/pages")
    if not any(s["path"] == storage for s in api(f"storages/localfiles/?project={pid}")):
        api("storages/localfiles/", dict(project=pid, title="Review images", path=storage,
                                        use_blob_urls=True, regex_filter="^$"))
    if project["label_config"].strip() != config.strip():
        raise ValueError("Project configuration differs")
    if not project["task_number"]:
        print(api(f"projects/{pid}/import?commit_to_project=true", tasks), flush=True)
    saved = {}
    for page in range(1, 1+((len(tasks)+99)//100)):
        batch = api(f"tasks/?project={pid}&page_size=100&page={page}&fields=all")
        if batch["total"] != len(tasks):
            raise ValueError("Unexpected task count. Refusing to append.")
        for t in batch["tasks"]:
            saved[t["data"]["key"]] = t
    if len(saved) != len(tasks):
        raise ValueError("Missing page or duplicate key")
    reviews = 0
    for task in tasks:
        data = task["data"]
        t = saved[data["key"]]
        if t["data"] != data or [dict(model_version=p["model_version"], result=p["result"])
                                 for p in t["predictions"]] != task["predictions"]:
            raise ValueError(f"Stored data or prediction differs on {data['key']}")
        reviews += len(t["annotations"])
        if data["queue"] == "review":
            print(data["key"], f"{URL}/projects/{pid}/data?task={t['id']}", flush=True)
        response = client.get(URL + data["image"], timeout=20)
        response.raise_for_status()
        if hashlib.sha256(response.content).hexdigest() != data["sha256"]:
            raise ValueError(f"Incorrect image for {data['key']}")
    print(f"Verified {len(saved)} live pages and predictions. Annotation count {reviews}")


if __name__ == "__main__":
    main()
