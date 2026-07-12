import os
import json
import numpy as np
import requests
from pypdf import PdfReader
from dotenv import load_dotenv

# Load env variables from root
load_dotenv()

class GeminiClient:
    """Helper to query the Gemini API directly via HTTP."""
    
    @staticmethod
    def get_api_key(passed_key: str = None) -> str:
        """Resolve the API key, preferring passed key, then env variable."""
        key = passed_key or os.getenv("GEMINI_API_KEY")
        if not key or key == "your_gemini_api_key_here":
            return ""
        return key

    @staticmethod
    def embed_text(text: str, api_key: str) -> list[float]:
        """Generate embedding vector using gemini-embedding-001 model."""
        if not api_key:
            raise ValueError("Gemini API Key is missing. Please set it in your environment or Settings panel.")
            
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-embedding-001:embedContent?key={api_key}"
        headers = {"Content-Type": "application/json"}
        payload = {
            "model": "models/gemini-embedding-001",
            "content": {
                "parts": [{"text": text}]
            }
        }
        
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=15)
            if response.status_code != 200:
                error_msg = response.json().get("error", {}).get("message", response.text)
                raise Exception(f"Gemini Embedding API Error: {error_msg}")
            
            data = response.json()
            return data["embedding"]["values"]
        except Exception as e:
            raise Exception(f"Failed to generate embedding: {str(e)}")

    @staticmethod
    def generate_chat_response(prompt: str, system_instruction: str, api_key: str) -> str:
        """Generate chatbot response using gemini-2.5-flash."""
        if not api_key:
            raise ValueError("Gemini API Key is missing. Please set it in your environment or Settings panel.")
            
        # We can use gemini-2.5-flash or gemini-1.5-flash
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
        headers = {"Content-Type": "application/json"}
        payload = {
            "contents": [
                {
                    "parts": [{"text": prompt}]
                }
            ],
            "systemInstruction": {
                "parts": [{"text": system_instruction}]
            },
            "generationConfig": {
                "temperature": 0.3,
                "topK": 40,
                "topP": 0.95,
                "maxOutputTokens": 2048
            }
        }
        
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=30)
            if response.status_code != 200:
                error_msg = response.json().get("error", {}).get("message", response.text)
                raise Exception(f"Gemini Generation API Error: {error_msg}")
            
            data = response.json()
            
            # Extract generated text from standard Gemini response path
            candidates = data.get("candidates", [])
            if not candidates:
                raise Exception("No response candidates returned from LLM.")
                
            parts = candidates[0].get("content", {}).get("parts", [])
            if not parts:
                raise Exception("LLM returned an empty response content.")
                
            return parts[0].get("text", "")
        except Exception as e:
            raise Exception(f"Failed to generate answer: {str(e)}")

    @staticmethod
    def transcribe_multimodal(base64_data: str, mime_type: str, api_key: str) -> str:
        """Use gemini-2.5-flash to transcribe text from scanned documents/images."""
        if not api_key:
            raise ValueError("Gemini API Key is missing. Please set it in your environment or Settings panel.")
            
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={api_key}"
        headers = {"Content-Type": "application/json"}
        payload = {
            "contents": [
                {
                    "parts": [
                        {
                            "inlineData": {
                                "mimeType": mime_type,
                                "data": base64_data
                            }
                        },
                        {
                            "text": "Perform OCR on this document/image. Transcribe all text, numbers, grades, tables, and marks verbatim. Do not add summaries, commentary, explanations, or intro/outro text. Just output the verbatim transcript."
                        }
                    ]
                }
            ],
            "generationConfig": {
                "temperature": 0.1
            }
        }
        
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=90)
            if response.status_code != 200:
                error_msg = response.json().get("error", {}).get("message", response.text)
                raise Exception(f"Gemini OCR API Error: {error_msg}")
            
            data = response.json()
            candidates = data.get("candidates", [])
            if not candidates:
                raise Exception("No response candidates returned from LLM.")
            parts = candidates[0].get("content", {}).get("parts", [])
            if not parts:
                raise Exception("LLM returned an empty transcription content.")
            return parts[0].get("text", "")
        except Exception as e:
            raise Exception(f"Multimodal OCR transcription failed: {str(e)}")


class OpenAIClient:
    """Helper to query the OpenAI API directly via HTTP."""
    
    @staticmethod
    def embed_text(text: str, api_key: str) -> list[float]:
        """Generate embedding vector using text-embedding-3-small model."""
        if not api_key:
            raise ValueError("OpenAI API Key is missing. Please set it in your Settings panel.")
            
        url = "https://api.openai.com/v1/embeddings"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}"
        }
        payload = {
            "model": "text-embedding-3-small",
            "input": text
        }
        
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=15)
            if response.status_code != 200:
                error_msg = response.json().get("error", {}).get("message", response.text)
                raise Exception(f"OpenAI Embedding API Error: {error_msg}")
            
            data = response.json()
            return data["data"][0]["embedding"]
        except Exception as e:
            raise Exception(f"Failed to generate OpenAI embedding: {str(e)}")

    @staticmethod
    def generate_chat_response(prompt: str, system_instruction: str, api_key: str) -> str:
        """Generate chatbot response using gpt-4o-mini."""
        if not api_key:
            raise ValueError("OpenAI API Key is missing. Please set it in your Settings panel.")
            
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}"
        }
        payload = {
            "model": "gpt-4o-mini",
            "messages": [
                {"role": "system", "content": system_instruction},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.3
        }
        
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=30)
            if response.status_code != 200:
                error_msg = response.json().get("error", {}).get("message", response.text)
                raise Exception(f"OpenAI Chat API Error: {error_msg}")
            
            data = response.json()
            choices = data.get("choices", [])
            if not choices:
                raise Exception("No response choices returned from OpenAI.")
                
            return choices[0].get("message", {}).get("content", "")
        except Exception as e:
            raise Exception(f"Failed to generate OpenAI answer: {str(e)}")

    @staticmethod
    def transcribe_image(base64_data: str, mime_type: str, api_key: str) -> str:
        """Use gpt-4o-mini to transcribe text from image."""
        if not api_key:
            raise ValueError("OpenAI API Key is missing. Please set it in your Settings panel.")
            
        url = "https://api.openai.com/v1/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}"
        }
        payload = {
            "model": "gpt-4o-mini",
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": "Perform OCR on this image. Transcribe all text, numbers, grades, tables, and marks verbatim. Do not add summaries, commentary, explanations, or intro/outro text. Just output the verbatim transcript."
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{mime_type};base64,{base64_data}"
                            }
                        }
                    ]
                }
            ],
            "temperature": 0.1
        }
        
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=60)
            if response.status_code != 200:
                error_msg = response.json().get("error", {}).get("message", response.text)
                raise Exception(f"OpenAI OCR API Error: {error_msg}")
            
            data = response.json()
            choices = data.get("choices", [])
            if not choices:
                raise Exception("No response choices returned from OpenAI.")
            return choices[0].get("message", {}).get("content", "")
        except Exception as e:
            raise Exception(f"Image OCR transcription failed: {str(e)}")


class DocumentProcessor:
    """Helper to parse files and chunk text."""
    
    @staticmethod
    def extract_text_from_file(file_path: str) -> str:
        """Extract text content from txt, md, or pdf files."""
        ext = os.path.splitext(file_path)[1].lower()
        
        if ext in ['.txt', '.md']:
            with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                return f.read()
                
        elif ext == '.pdf':
            reader = PdfReader(file_path)
            text_parts = []
            for i, page in enumerate(reader.pages):
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)
            return "\n\n--- Page Break ---\n\n".join(text_parts)
            
        else:
            raise ValueError(f"Unsupported file format: {ext}")

    @staticmethod
    def chunk_text(text: str, filename: str, chunk_size: int = 800, overlap: int = 150) -> list[dict]:
        """Splits a document text into structured semantic overlap chunks."""
        paragraphs = text.split('\n\n')
        chunks = []
        current_chunk = []
        current_length = 0
        
        for para in paragraphs:
            para = para.strip()
            if not para:
                continue
                
            if len(para) > chunk_size:
                # Split large paragraphs into sentences
                sentences = para.replace('! ', '. ').replace('? ', '. ').split('. ')
                for sentence in sentences:
                    sentence = sentence.strip()
                    if not sentence:
                        continue
                        
                    if len(sentence) > chunk_size:
                        # Split very long sentences by words
                        words = sentence.split(' ')
                        for word in words:
                            if current_length + len(word) + 1 > chunk_size:
                                chunk_text = " ".join(current_chunk)
                                if chunk_text:
                                    chunks.append(chunk_text)
                                overlap_words = current_chunk[-max(1, int(overlap/10)):] if len(current_chunk) > 5 else []
                                current_chunk = overlap_words + [word]
                                current_length = sum(len(w) + 1 for w in current_chunk)
                            else:
                                current_chunk.append(word)
                                current_length += len(word) + 1
                    else:
                        if current_length + len(sentence) + 2 > chunk_size:
                            chunk_text = ". ".join(current_chunk) + "."
                            chunks.append(chunk_text)
                            current_chunk = [sentence]
                            current_length = len(sentence)
                        else:
                            current_chunk.append(sentence)
                            current_length += len(sentence) + 2
            else:
                if current_length + len(para) + 2 > chunk_size:
                    chunk_text = "\n\n".join(current_chunk)
                    chunks.append(chunk_text)
                    current_chunk = [para]
                    current_length = len(para)
                else:
                    current_chunk.append(para)
                    current_length += len(para) + 2
                    
        if current_chunk:
            chunk_text = "\n\n".join(current_chunk)
            chunks.append(chunk_text)
            
        result = []
        for idx, content in enumerate(chunks):
            content = content.strip()
            if len(content) < 15:  # Ignore trivial/short lines
                continue
            result.append({
                "id": f"{filename}_chunk_{idx}",
                "document": filename,
                "content": content,
                "index": idx
            })
        return result


class SimpleVectorStore:
    """In-memory Vector Database using numpy cosine similarity and JSON persistence."""
    
    def __init__(self, storage_path: str = "data/vector_store.json"):
        self.storage_path = storage_path
        self.chunks = []
        self.load()

    def load(self):
        """Load vector store from disk if it exists."""
        if os.path.exists(self.storage_path):
            try:
                with open(self.storage_path, 'r', encoding='utf-8') as f:
                    self.chunks = json.load(f)
            except Exception as e:
                print(f"Error loading vector store: {e}")
                self.chunks = []

    def save(self):
        """Save vector store to disk."""
        # Ensure parent folder exists
        os.makedirs(os.path.dirname(self.storage_path), exist_ok=True)
        try:
            with open(self.storage_path, 'w', encoding='utf-8') as f:
                json.dump(self.chunks, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"Error saving vector store: {e}")

    def add_chunks(self, new_chunks: list[dict], embeddings: list[list[float]], provider: str = "gemini"):
        """Add chunks alongside their calculated embeddings and provider tag."""
        for chunk, embedding in zip(new_chunks, embeddings):
            # Store everything together
            chunk_data = chunk.copy()
            chunk_data["embedding"] = embedding
            chunk_data["provider"] = provider
            
            # Use provider-specific chunk ID to keep indexes isolated
            chunk_id = f"{provider}_{chunk['id']}"
            chunk_data["id"] = chunk_id
            
            # Remove older version if chunk ID already exists
            self.chunks = [c for c in self.chunks if c["id"] != chunk_id]
            self.chunks.append(chunk_data)
        self.save()

    def get_all_documents(self, provider: str = "gemini") -> dict:
        """Returns dict of unique documents and their stats for a given provider."""
        doc_stats = {}
        for chunk in self.chunks:
            if chunk.get("provider", "gemini") != provider:
                continue
            doc_name = chunk["document"]
            if doc_name not in doc_stats:
                doc_stats[doc_name] = {
                    "filename": doc_name,
                    "chunks": 0,
                    "size_chars": 0
                }
            doc_stats[doc_name]["chunks"] += 1
            doc_stats[doc_name]["size_chars"] += len(chunk["content"])
        return doc_stats

    def delete_document(self, filename: str, provider: str = "gemini"):
        """Deletes all chunks belonging to a specific document for a given provider."""
        original_count = len(self.chunks)
        self.chunks = [c for c in self.chunks if not (c["document"] == filename and c.get("provider", "gemini") == provider)]
        if len(self.chunks) != original_count:
            self.save()
            return True
        return False

    def clear(self):
        """Wipes the entire vector store."""
        self.chunks = []
        self.save()

    def query(self, query_vector: list[float], provider: str = "gemini", top_k: int = 4) -> list[dict]:
        """Calculates cosine similarity and returns top_k matching chunks for the active provider."""
        # Filter chunks by provider to avoid shape mismatch during math operations
        provider_chunks = [c for c in self.chunks if c.get("provider", "gemini") == provider]
        if not provider_chunks:
            return []
            
        qv = np.array(query_vector)
        qv_norm = np.linalg.norm(qv)
        if qv_norm == 0:
            return []
            
        results = []
        for chunk in provider_chunks:
            cv = np.array(chunk["embedding"])
            cv_norm = np.linalg.norm(cv)
            if cv_norm == 0:
                continue
                
            similarity = float(np.dot(qv, cv) / (qv_norm * cv_norm))
            
            # Create a return copy without the embedding array to keep payloads light
            chunk_copy = {k: v for k, v in chunk.items() if k != "embedding"}
            chunk_copy["similarity"] = round(similarity, 4)
            results.append(chunk_copy)
            
        # Sort by similarity score in descending order
        results.sort(key=lambda x: x["similarity"], reverse=True)
        return results[:top_k]


# Simple CLI validation logic
if __name__ == "__main__":
    print("Testing Custom RAG Engine...")
    store = SimpleVectorStore()
    print(f"Loaded store with {len(store.chunks)} chunks.")
    
    # Test doc chunker
    dummy_text = "Google Gemini is a family of multimodal AI models. " * 30
    chunks = DocumentProcessor.chunk_text(dummy_text, "test.txt")
    print(f"Split test text into {len(chunks)} chunks.")
