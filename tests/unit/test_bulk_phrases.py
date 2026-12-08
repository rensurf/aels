from unittest.mock import MagicMock

from botocore.exceptions import ClientError

from src.db.phrases import PhrasesClient


def client():
    instance = PhrasesClient.__new__(PhrasesClient)
    instance.table = MagicMock()
    return instance


def test_import_preserves_existing_and_deduplicates_batch():
    db = client()
    db.table.query.side_effect = [
        {"Items": [{"text": "Other phrase"}], "LastEvaluatedKey": {"phrase_id": "a"}},
        {"Items": [{"text": "Hello!"}]},
    ]
    result = db.import_phrases("u1", [
        {"text": " hello ", "japanese": "こんにちは"},
        {"text": "New phrase", "japanese": "新しい表現"},
        {"text": "NEW PHRASE.", "japanese": "新しい表現"},
    ])
    assert result == {"received": 3, "created": 1, "duplicates": 2}
    db.table.put_item.assert_called_once()
    kwargs = db.table.put_item.call_args.kwargs
    assert kwargs["Item"]["repetitions"] == 0
    assert kwargs["ConditionExpression"] == "attribute_not_exists(phrase_id)"
    assert db.table.query.call_count == 2


def test_retry_conflict_does_not_overwrite():
    db = client()
    db.table.query.return_value = {"Items": []}
    db.table.put_item.side_effect = ClientError(
        {"Error": {"Code": "ConditionalCheckFailedException"}}, "PutItem"
    )
    assert db.import_phrases("u1", [{"text": "Hello", "japanese": "こんにちは"}]) == {
        "received": 1, "created": 0, "duplicates": 1
    }
