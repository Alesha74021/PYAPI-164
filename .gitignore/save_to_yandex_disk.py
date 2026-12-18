import requests
import json
import time
from urllib.parse import quote


def main():
    print("=== Загрузчик котиков на Яндекс.Диск ===")

    # 1. Входные данные — с простой проверкой, чтобы не запускаться с пустыми значениями
    group_name = input("Введите название вашей группы в Нетологии (будет названием папки): ").strip()
    text = input("Введите текст для картинок (будет написан на котах): ").strip()
    token = input("Введите токен Полигона Яндекс.Диска: ").strip()

    if not group_name or not text or not token:
        print("❌ Название группы, текст и токен не могут быть пустыми.")
        return

    num_pics = 3  # Количество картинок для генерации

    headers = {"Authorization": f"OAuth {token}"}
    folder_path = f"disk:/{group_name}"

    # 2. Создаём папку на Яндекс.Диске
    print(f"\n⏳ Создаю папку '{group_name}' на Яндекс.Диске...")
    create_folder_url = f"https://cloud-api.yandex.net/v1/disk/resources?path={quote(folder_path)}"
    res = requests.put(create_folder_url, headers=headers)

    if res.status_code == 201:
        print(f"✅ Папка '{group_name}' успешно создана.")
    elif res.status_code == 409:
        print(f"ℹ️ Папка '{group_name}' уже существует.")
    else:
        print(f"❌ Ошибка создания папки: {res.status_code} {res.text}")
        return

    json_info = []
    uploaded = 0  # сколько картинок реально загрузилось

    # 3. Скачиваем картинки с cataas.com и загружаем их на Диск
    for i in range(1, num_pics + 1):
        cat_url = f"https://cataas.com/cat?text={quote(text)}"
        filename = f"cat_{text}_{i}.jpg"
        disk_file_path = f"{folder_path}/{filename}"

        print(f"\n⏳ Скачиваю картинку {i} с текстом '{text}'...")
        img_res = requests.get(cat_url, timeout=15)

        if img_res.status_code == 200 and 'image' in img_res.headers.get('Content-Type', ''):
            upload_url_req = f"https://cloud-api.yandex.net/v1/disk/resources/upload?path={quote(disk_file_path)}&overwrite=true"
            url_res = requests.get(upload_url_req, headers=headers)

            if url_res.status_code == 200:
                upload_href = url_res.json().get("href")
                upload_res = requests.put(upload_href, data=img_res.content)

                if upload_res.status_code == 201:
                    print(f"✅ Картинка {filename} загружена на Диск.")
                    json_info.append({
                        "filename": filename,
                        "text": text,
                        "yandex_disk_path": disk_file_path,
                        "source_url": cat_url,
                        "upload_time": time.strftime("%Y-%m-%d %H:%M:%S")
                    })
                    uploaded += 1
                else:
                    print(f"❌ Ошибка загрузки картинки на Диск: {upload_res.status_code}")
            else:
                print(f"❌ Ошибка получения ссылки для загрузки: {url_res.status_code}")
        else:
            print(f"❌ Не удалось скачать картинку с cataas.com. Статус: {img_res.status_code}")

        time.sleep(1.5)

    # 4. Сохраняем JSON-отчёт локально (даже если загрузок было 0 — так видно результат)
    json_filename = f"{group_name}_info.json"
    with open(json_filename, "w", encoding="utf-8") as f:
        json.dump(json_info, f, ensure_ascii=False, indent=4)
    print(f"\n💾 Локальный JSON-файл '{json_filename}' сохранён.")

    # 5. Загружаем JSON-файл на Яндекс.Диск в ту же папку
    upload_json_path = f"{folder_path}/{json_filename}"
    upload_url_req = f"https://cloud-api.yandex.net/v1/disk/resources/upload?path={quote(upload_json_path)}&overwrite=true"
    url_res = requests.get(upload_url_req, headers=headers)

    if url_res.status_code == 200:
        upload_href = url_res.json().get("href")
        with open(json_filename, "rb") as f:
            upload_res = requests.put(upload_href, data=f)
        if upload_res.status_code == 201:
            print(f"✅ JSON-файл успешно загружен на Яндекс.Диск!")
        else:
            print(f"❌ Ошибка загрузки JSON на Диск: {upload_res.status_code}")
    else:
        print(f"❌ Ошибка получения ссылки для загрузки JSON.")

    # 6. Короткий итог — чтобы было видно, сколько из 3 картинок реально на Диске
    print(f"\n🎉 Готово! Загружено картинок: {uploaded} из {num_pics}.")
    print("Проверьте папку с названием вашей группы на Яндекс.Диске.")


if __name__ == "__main__":
    main()