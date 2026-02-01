import streamlit as st
import requests
import csv
import time
import re
import io
from typing import List, Dict


def fetch_appstore_reviews(app_url: str, max_reviews: int, status_placeholder) -> List[Dict]:
    """
    Загружает отзывы из официального App Store RSS API (RU)
    и возвращает список словарей с отзывами
    """

    # --- Извлекаем app_id ---
    match = re.search(r'id(\d+)', app_url)
    if not match:
        raise ValueError("Не удалось извлечь app_id из ссылки")

    app_id = match.group(1)

    country = "ru"
    reviews_per_page = 100
    max_pages = (max_reviews // reviews_per_page) + 1

    collected_reviews: List[Dict] = []

    for page in range(1, max_pages + 1):
        if len(collected_reviews) >= max_reviews:
            break

        status_placeholder.info(f"Загружается страница {page} | Собрано: {len(collected_reviews)}")

        url = (
            f"https://itunes.apple.com/{country}/rss/customerreviews/"
            f"page={page}/id={app_id}/sortby=mostrecent/json"
        )

        response = requests.get(url, timeout=15)
        if response.status_code != 200:
            break

        data = response.json()
        entries = data.get("feed", {}).get("entry", [])

        # первая entry — данные приложения
        if isinstance(entries, list):
            entries = entries[1:]
        else:
            break

        if not entries:
            break

        for entry in entries:
            if len(collected_reviews) >= max_reviews:
                break

            def safe_get(path: List[str]) -> str:
                current = entry
                for key in path:
                    if not isinstance(current, dict):
                        return ""
                    current = current.get(key, {})
                return current if isinstance(current, str) else ""

            collected_reviews.append({
                "review_id": safe_get(["id", "label"]),
                "author_name": safe_get(["author", "name", "label"]),
                "review_title": safe_get(["title", "label"]),
                "review_text": safe_get(["content", "label"]),
                "rating": safe_get(["im:rating", "label"]),
                "review_date": safe_get(["updated", "label"]),
                "app_version": safe_get(["im:version", "label"]),
            })

        time.sleep(0.4)

    return collected_reviews


def reviews_to_csv_bytes(reviews: List[Dict]) -> bytes:
    """
    Сохраняет отзывы в CSV и возвращает bytes (для download_button)
    """
    output = io.StringIO()
    fieldnames = [
        "review_id",
        "author_name",
        "review_title",
        "review_text",
        "rating",
        "review_date",
        "app_version",
    ]

    writer = csv.DictWriter(output, fieldnames=fieldnames)
    writer.writeheader()
    for review in reviews:
        writer.writerow(review)

    return output.getvalue().encode("utf-8")


# ================= STREAMLIT UI =================

st.set_page_config(
    page_title="App Store Reviews Parser",
    layout="centered"
)

st.title("📱 App Store Reviews Parser (RU)")
st.caption("Официальный RSS API Apple · Без HTML-скрейпинга")

app_url = st.text_input(
    "Ссылка на приложение в App Store",
    placeholder="https://apps.apple.com/ru/app/...."
)

max_reviews = st.number_input(
    "Максимум отзывов",
    min_value=1,
    max_value=1000,
    value=500,
    step=100
)

start_button = st.button("🚀 Собрать отзывы")

status_placeholder = st.empty()

if start_button:
    if not app_url:
        st.error("Введите ссылку на приложение")
    else:
        try:
            with st.spinner("Сбор отзывов..."):
                reviews = fetch_appstore_reviews(
                    app_url=app_url,
                    max_reviews=max_reviews,
                    status_placeholder=status_placeholder
                )

            if not reviews:
                st.warning("Отзывы не найдены")
            else:
                st.success(f"✅ Собрано отзывов: {len(reviews)}")

                csv_bytes = reviews_to_csv_bytes(reviews)

                st.download_button(
                    label="⬇️ Скачать reviews.csv",
                    data=csv_bytes,
                    file_name="reviews.csv",
                    mime="text/csv"
                )

                st.subheader("Превью данных")
                st.dataframe(reviews[:10])

        except Exception as e:
            st.error(f"Ошибка: {e}")
