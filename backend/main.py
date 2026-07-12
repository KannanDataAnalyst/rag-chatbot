import os
import shutil
from fastapi import FastAPI, UploadFile, File, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

from backend.rag_engine import SimpleVectorStore, DocumentProcessor, GeminiClient, OpenAIClient

# Reload dotenv
load_dotenv()

app = FastAPI(title="Dual-Provider RAG Chatbot API", version="1.0.0")

# Enable CORS for all origins to make local frontend development seamless
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Directories
UPLOADS_DIR = "data/uploads"
os.makedirs(UPLOADS_DIR, exist_ok=True)

# Initialize global Vector Store
vector_store = SimpleVectorStore()

class QueryRequest(BaseModel):
    query: str
    top_k: int = 4

@app.get("/api/settings")
async def get_settings():
    """Verify which API Keys are configured in the environment."""
    has_gemini = bool(os.getenv("GEMINI_API_KEY")) and os.getenv("GEMINI_API_KEY") != "your_gemini_api_key_here"
    has_openai = bool(os.getenv("OPENAI_API_KEY")) and os.getenv("OPENAI_API_KEY") != "your_openai_api_key_here"
    return {
        "has_gemini_key": has_gemini,
        "has_openai_key": has_openai
    }

@app.get("/api/documents")
async def get_documents(x_provider: str = Header("gemini")):
    """List all documents currently loaded in the vector store for the active provider."""
    provider = x_provider.lower().strip()
    try:
        stats = vector_store.get_all_documents(provider=provider)
        return {"documents": list(stats.values())}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/upload")
async def upload_document(
    file: UploadFile = File(...),
    x_provider: str = Header("gemini"),
    x_api_key: str = Header(None),
    x_gemini_key: str = Header(None)
):
    """Upload a file, chunk it, embed it, and add it to the vector store."""
    # Sanitize and normalize filename to prevent Windows console encoding crashes on print
    import re
    import unicodedata
    normalized_filename = unicodedata.normalize('NFKD', file.filename).encode('ascii', 'ignore').decode('ascii')
    safe_filename = re.sub(r'[^a-zA-Z0-9._\-\s]', '', normalized_filename).strip()
    if not safe_filename:
        safe_filename = f"file_{abs(hash(file.filename))}"

    provider = x_provider.lower().strip()
    if provider not in ["gemini", "openai"]:
        raise HTTPException(status_code=400, detail=f"Unsupported provider: {provider}")

    # Resolve API Key
    api_key = x_api_key or x_gemini_key
    if not api_key:
        if provider == "gemini":
            api_key = os.getenv("GEMINI_API_KEY")
        elif provider == "openai":
            api_key = os.getenv("OPENAI_API_KEY")

    if not api_key or api_key == "your_gemini_api_key_here" or api_key == "your_openai_api_key_here":
        raise HTTPException(
            status_code=400, 
            detail=f"{provider.capitalize()} API Key is missing. Provide it in the backend .env or via the Settings panel in the frontend UI."
        )

    # Validate file extension
    ext = os.path.splitext(safe_filename)[1].lower()
    allowed_exts = ['.txt', '.md', '.pdf', '.png', '.jpg', '.jpeg', '.webp']
    if ext not in allowed_exts:
        raise HTTPException(
            status_code=400, 
            detail=f"Unsupported file format: {ext}. Supported formats: {', '.join(allowed_exts)}"
        )

    # Save file locally with provider prefix to keep physical files isolated
    file_path = os.path.join(UPLOADS_DIR, f"{provider}_{safe_filename}")
    try:
        # Determine mime type
        if ext == '.pdf':
            mime_type = 'application/pdf'
        elif ext in ['.jpg', '.jpeg']:
            mime_type = 'image/jpeg'
        elif ext == '.png':
            mime_type = 'image/png'
        elif ext == '.webp':
            mime_type = 'image/webp'
        else:
            mime_type = 'text/plain'

        text = ""
        is_image = ext in ['.png', '.jpg', '.jpeg', '.webp']

        if is_image:
            import base64
            # Read and encode image to base64
            file_bytes = await file.read()
            base64_data = base64.b64encode(file_bytes).decode('utf-8')
            
            # Save a copy locally
            with open(file_path, "wb") as buffer:
                buffer.write(file_bytes)
                
            print(f"Transcribing image '{safe_filename}' using {provider} OCR...")
            if provider == "gemini":
                text = GeminiClient.transcribe_multimodal(base64_data, mime_type, api_key)
            else:
                text = OpenAIClient.transcribe_image(base64_data, mime_type, api_key)
        else:
            # For PDFs and text files, save first
            with open(file_path, "wb") as buffer:
                shutil.copyfileobj(file.file, buffer)

            if ext == '.pdf':
                # First extract text normally
                text = DocumentProcessor.extract_text_from_file(file_path)
                
                # Check if it is a scanned PDF (no/low text content)
                if len(text.strip()) < 50:
                    print(f"PDF '{safe_filename}' appears to be scanned (extracted {len(text)} chars). Using multimodal OCR...")
                    if provider == "openai":
                        raise HTTPException(
                            status_code=400,
                            detail="OpenAI does not natively support OCR for scanned PDFs. Please switch your provider to Google Gemini, or convert the PDF pages to PNG/JPG images first."
                        )
                    
                    import base64
                    with open(file_path, "rb") as f:
                        file_bytes = f.read()
                    base64_data = base64.b64encode(file_bytes).decode('utf-8')
                    
                    print(f"Transcribing scanned PDF '{safe_filename}' using Gemini Multimodal OCR...")
                    text = GeminiClient.transcribe_multimodal(base64_data, "application/pdf", api_key)
            else:
                # Text/Markdown files
                text = DocumentProcessor.extract_text_from_file(file_path)

        # Chunk the transcribed or extracted text
        chunks = DocumentProcessor.chunk_text(text, safe_filename)
        if not chunks:
            raise Exception("No text content could be extracted or transcribed from the document.")

        # Generate embeddings for each chunk based on provider
        print(f"Generating {provider} embeddings for {len(chunks)} chunks of '{safe_filename}'...")
        embeddings = []
        for i, chunk in enumerate(chunks):
            try:
                if provider == "gemini":
                    emb = GeminiClient.embed_text(chunk["content"], api_key)
                else:
                    emb = OpenAIClient.embed_text(chunk["content"], api_key)
                embeddings.append(emb)
            except Exception as e:
                print(f"Embedding failure on chunk {i}: {e}")
                # Clean up local file before raising
                if os.path.exists(file_path):
                    os.remove(file_path)
                raise HTTPException(
                    status_code=502, 
                    detail=f"Failed to generate embedding for chunk {i}: {str(e)}"
                )

        # Save to store with provider tag
        vector_store.add_chunks(chunks, embeddings, provider=provider)
        return {
            "message": f"Successfully ingested {safe_filename} using {provider}",
            "chunks_count": len(chunks)
        }
        
    except HTTPException as he:
        raise he
    except Exception as e:
        import traceback
        traceback.print_exc()
        # Clean up local file on exception
        if os.path.exists(file_path):
            os.remove(file_path)
        raise HTTPException(status_code=500, detail=str(e))

@app.delete("/api/documents/{filename}")
async def delete_document(
    filename: str,
    x_provider: str = Header("gemini")
):
    """Delete a document from the store and remove its raw file."""
    provider = x_provider.lower().strip()
    deleted = vector_store.delete_document(filename, provider=provider)
    
    # Remove file from uploads
    file_path = os.path.join(UPLOADS_DIR, f"{provider}_{filename}")
    if os.path.exists(file_path):
        os.remove(file_path)
        deleted = True
        
    if deleted:
        return {"message": f"Successfully deleted document {filename} from {provider} index"}
    else:
        raise HTTPException(status_code=404, detail=f"Document {filename} not found in {provider} index.")

@app.delete("/api/documents")
async def clear_index():
    """Clear all documents and embeddings across all providers."""
    try:
        vector_store.clear()
        
        # Clean uploads folder
        if os.path.exists(UPLOADS_DIR):
            shutil.rmtree(UPLOADS_DIR)
            os.makedirs(UPLOADS_DIR, exist_ok=True)
            
        return {"message": "All documents cleared and vector database reset."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/query")
async def query_chatbot(
    request: QueryRequest,
    x_provider: str = Header("gemini"),
    x_api_key: str = Header(None),
    x_gemini_key: str = Header(None)
):
    """Query the RAG chatbot with context from the vector store."""
    provider = x_provider.lower().strip()
    if provider not in ["gemini", "openai"]:
        raise HTTPException(status_code=400, detail=f"Unsupported provider: {provider}")

    # Resolve API Key
    api_key = x_api_key or x_gemini_key
    if not api_key:
        if provider == "gemini":
            api_key = os.getenv("GEMINI_API_KEY")
        elif provider == "openai":
            api_key = os.getenv("OPENAI_API_KEY")

    if not api_key or api_key == "your_gemini_api_key_here" or api_key == "your_openai_api_key_here":
        raise HTTPException(
            status_code=400, 
            detail=f"{provider.capitalize()} API Key is missing. Provide it in the backend .env or via the Settings panel in the frontend UI."
        )
        
    if not request.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty.")

    try:
        # 1. Embed query
        if provider == "gemini":
            query_vector = GeminiClient.embed_text(request.query, api_key)
        else:
            query_vector = OpenAIClient.embed_text(request.query, api_key)
        
        # 2. Search vector store (filtering by provider)
        matched_chunks = vector_store.query(query_vector, provider=provider, top_k=request.top_k)
        
        # 3. Handle empty store case gracefully
        if not matched_chunks:
            system_instruction = (
                f"You are an AI chatbot. Note: No context documents have been ingested yet using the {provider} engine.\n"
                "Let the user know that they haven't uploaded any documents yet for this provider, but try to answer "
                "their question generally based on your pre-trained knowledge."
            )
            prompt = request.query
            if provider == "gemini":
                response_text = GeminiClient.generate_chat_response(prompt, system_instruction, api_key)
            else:
                response_text = OpenAIClient.generate_chat_response(prompt, system_instruction, api_key)
                
            return {
                "answer": response_text,
                "sources": []
            }
            
        # 4. Format context
        context_parts = []
        for idx, chunk in enumerate(matched_chunks):
            context_parts.append(
                f"--- SOURCE {idx+1}: {chunk['document']} (Similarity: {chunk['similarity']}) ---\n"
                f"{chunk['content']}"
            )
        context_text = "\n\n".join(context_parts)
        
        # 5. Build prompt and system instructions
        system_instruction = (
            f"You are a helpful, precise RAG chatbot powered by {provider.capitalize()} designed to answer questions based on the provided context documents.\n"
            "Guidelines:\n"
            "1. Answer the query truthfully using the provided context chunks. Be detailed and thorough.\n"
            "2. Cite your sources inline where appropriate, e.g., 'As stated in [document.txt]...'.\n"
            "3. If the answer cannot be found or inferred from the provided context, state that clearly but "
            "provide a general answer using your existing knowledge if helpful, clearly separating your knowledge from the document context.\n"
            "4. Keep your tone professional, structured, and clear."
        )
        
        prompt = (
            f"Context Documents:\n"
            f"=========================================\n"
            f"{context_text}\n"
            f"=========================================\n\n"
            f"User Question: {request.query}\n\n"
            f"Answer:"
        )
        
        # 6. Ask LLM
        if provider == "gemini":
            response_text = GeminiClient.generate_chat_response(prompt, system_instruction, api_key)
        else:
            response_text = OpenAIClient.generate_chat_response(prompt, system_instruction, api_key)
        
        return {
            "answer": response_text,
            "sources": matched_chunks
        }
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="127.0.0.1", port=8000, reload=True)
