import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import app as wordmate_app


@pytest.fixture
def client(tmp_path, monkeypatch):
    test_db = tmp_path / "test_wordmate.db"
    monkeypatch.setattr(wordmate_app, "DATABASE_PATH", test_db)
    wordmate_app.init_db()
    wordmate_app.app.config["TESTING"] = True
    with wordmate_app.app.test_client() as test_client:
        yield test_client


def test_validate_word_valid_data_returns_word_and_no_error():
    # Arrange
    form = {
        "english_word": "Apple",
        "translation": "яблуко",
        "example_sentence": "I eat an apple.",
    }

    # Act
    word, error = wordmate_app.validate_word(form)

    # Assert
    assert error is None
    assert word["english_word"] == "Apple"
    assert word["translation"] == "яблуко"


def test_add_word_valid_data_saves_word(client):
    # Arrange
    data = {
        "english_word": "Book",
        "translation": "книга",
        "example_sentence": "This is a good book.",
    }

    # Act
    response = client.post("/add", data=data, follow_redirects=True)

    # Assert
    assert response.status_code == 200
    assert b"Book" in response.data


def test_validate_word_empty_translation_returns_error():
    # Arrange
    form = {
        "english_word": "Apple",
        "translation": "   ",
        "example_sentence": "",
    }

    # Act
    word, error = wordmate_app.validate_word(form)

    # Assert
    assert word is None
    assert error == "English word and translation are required."


def test_add_word_duplicate_case_insensitive_returns_400(client):
    # Arrange
    client.post(
        "/add",
        data={"english_word": "Apple", "translation": "яблуко", "example_sentence": ""},
    )

    # Act
    response = client.post(
        "/add",
        data={"english_word": "apple", "translation": "Яблуко", "example_sentence": ""},
    )

    # Assert
    assert response.status_code == 400
    assert b"This word already exists." in response.data


def test_get_all_words_sorted_alphabetically(client):
    # Arrange
    for word, translation in [("zebra", "зебра"), ("Apple", "яблуко"), ("moon", "місяць")]:
        client.post(
            "/add",
            data={"english_word": word, "translation": translation, "example_sentence": ""},
        )

    # Act
    words = wordmate_app.get_all_words()
    result = [row["english_word"] for row in words]

    # Assert
    assert result == ["Apple", "moon", "zebra"]