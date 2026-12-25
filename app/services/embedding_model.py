from functools import lru_cache
from threading import Lock

from app.core.constants import MODEL_NAME

_model_lock = Lock()


@lru_cache(maxsize=1)
def _load_model():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(MODEL_NAME)


def get_ai_model():
    with _model_lock:
        return _load_model()
