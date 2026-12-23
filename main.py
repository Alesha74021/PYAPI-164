import json
import os
import re
from datetime import datetime, timezone
from getpass import getpass

import requests

GROUP_NAME = "PY-123"          # <-- ВПИШИТЕ название своей группы в Нетологии
IMAGES_COUNT = 1               # сколько картинок загрузить
JSON_NAME = "upload_info.json"
CATAAS_URL = "https://cataas.com/cat/says/{text}"
YA_BASE_URL = "https://cloud-api.yandex.net/v1/disk"


def safe_filename(text: str, ext: str = ".jpg", max_len: int = 100) -> str:
    """Имя файла = текст пользователя, но без запрещённых символов."""
    name = re.sub(r'[\\/:*?"<>|\r\n\t]+', "_", text)
    name = re.sub(r"\s+", " ", name).strip(" ._")
    return (name[:max_len].strip(" ._") or "cat") + ext


def get_cat_image(text: str) -> tuple[bytes, str]:
    """Скачиваем кота с надписью. Возвращаем байты и URL источника."""
    url = CATAAS_URL.format(text=requests.utils.quote(text))
    response = requests.get(url, params={"fontSize": 50, "fontColor": "white"}, timeout=60)
    response.raise_for_status()
    if not response.headers.get("Content-Type", "").startswith("image"):
        raise RuntimeError("cataas вернул не картинку")
    return response.content, response.url


class YandexDiskClient:
    def __init__(self, token: str):
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"OAuth {token}",   # именно OAuth, не Bearer
            "Accept": "application/json",
        })

    def _request(self, method, url, **kwargs):
        response = self.session.request(method, url, timeout=60, **kwargs)
        if response.status_code >= 400:
            raise RuntimeError(f"{response.status_code}: {response.text[:300]}")
        return response

    def create_folder(self, path: str) -> bool:
        response = self.session.put(f"{YA_BASE_URL}/resources", params={"path": path}, timeout=60)
        if response.status_code == 201:
            return True
        if response.status_code == 409:      # папка уже существует
            return False
        raise RuntimeError(f"{response.status_code}: {response.text[:300]}")

    def upload_bytes(self, disk_path: str, data: bytes, overwrite: bool = True):
        link = self._request(
            "GET", f"{YA_BASE_URL}/resources/upload",
            params={"path": disk_path, "overwrite": str(overwrite).lower()},
        ).json()
        response = requests.put(link["href"], data=data, timeout=120)  # без токена!
        if response.status_code not in (201, 202):
            raise RuntimeError(f"{response.status_code}: {response.text[:300]}")

    def get_meta(self, disk_path: str) -> dict:
        return self._request("GET", f"{YA_BASE_URL}/resources", params={"path": disk_path}).json()


def main():
    text = input("Введите текст для картинки: ").strip()
    if not text:
        print("Текст не может быть пустым.")
        return

    token = os.getenv("YANDEX_DISK_TOKEN") or getpass("Введите токен с Полигона Яндекс.Диска: ").strip()
    if not token:
        print("Токен не введён.")
        return

    disk = YandexDiskClient(token)
    folder = f"disk:/{GROUP_NAME}"
    print("Папка создана." if disk.create_folder(folder) else "Папка уже существует — используем её.")

    result = []
    base_name = safe_filename(text)
    stem, ext = os.path.splitext(base_name)

    for i in range(1, IMAGES_COUNT + 1):
        file_name = base_name if i == 1 else f"{stem}_{i}{ext}"
        disk_path = f"{folder}/{file_name}"

        content, source_url = get_cat_image(text)
        disk.upload_bytes(disk_path, content)
        meta = disk.get_meta(disk_path)

        result.append({
            "file_name": file_name,
            "text": text,
            "disk_path": meta.get("path"),
            "size": meta.get("size"),
            "mime_type": meta.get("mime_type"),
            "md5": meta.get("md5"),
            "sha256": meta.get("sha256"),
            "created": meta.get("created"),
            "modified": meta.get("modified"),
            "source_url": source_url,
        })
        print(f"Загружено: {disk_path} ({len(content)} байт)")

    payload = {
        "group": GROUP_NAME,
        "folder": folder,
        "uploaded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "files_count": len(result),
        "files": result,
    }
    with open(JSON_NAME, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print(f"Информация сохранена в {JSON_NAME}")

    with open(JSON_NAME, "rb") as f:        # бонус: сам JSON тоже на Диске
        disk.upload_bytes(f"{folder}/{JSON_NAME}", f.read())
    print("JSON также загружен на Яндекс.Диск.")


if __name__ == "__main__":
    main()
