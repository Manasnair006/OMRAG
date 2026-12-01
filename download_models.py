from sentence_transformers import SentenceTransformer
from faster_whisper import WhisperModel

SentenceTransformer("BAAI/bge-small-en-v1.5")
WhisperModel("base", device="cpu", compute_type="int8")
print("Models cached.")