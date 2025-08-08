# from fastapi import FastAPI, HTTPException
# from pydantic import BaseModel
# from typing import List
# import os
# from dotenv import load_dotenv
# from langchain_community.embeddings import OllamaEmbeddings
# from langchain_chroma import Chroma
# from langchain.prompts import ChatPromptTemplate
# from langchain_groq import ChatGroq
# from langchain.retrievers import ContextualCompressionRetriever
# from langchain.retrievers.document_compressors import LLMChainExtractor

# app = FastAPI()
# load_dotenv()
# # Initialize Groq API client
# groq_api_key = os.getenv("GROQ_API_KEY")

# # Function to load vector database
# def load_vector_db(vector_db_path):
#     embeddings = OllamaEmbeddings(model="nomic-embed-text")
#     vector_db = Chroma(persist_directory=vector_db_path, embedding_function=embeddings)
#     return vector_db

# # Initialize vector database
# vector_db_path = "vector_db"
# vector_db = load_vector_db(vector_db_path)
# print("Vector database loaded successfully\n")

# # Setup re-ranking
# llm = ChatGroq(
#     groq_api_key=groq_api_key,
#     model="llama3-8b-8192"
# )
# compressor = LLMChainExtractor.from_llm(llm)
# compression_retriever = ContextualCompressionRetriever(
#     base_compressor=compressor,
#     base_retriever=vector_db.as_retriever(search_kwargs={"k": 5})
# )

# # Define the template for responding with document context
# template = """Answer the question based ONLY on the following context:
# {context}
# Question: {question}
# """
# prompt = ChatPromptTemplate.from_template(template)

# class Query(BaseModel):
#     question: str

# class DocumentInfo(BaseModel):
#     page: str
#     link: str
#     snippet: str

# class Response(BaseModel):
#     answer: str
#     retrieved_documents: List[DocumentInfo]

# @app.post("/ask", response_model=Response)
# async def ask_question(query: Query):
#     try:
#         # Retrieve and re-rank documents
#         retrieved_docs = compression_retriever.get_relevant_documents(query.question)
        
#         # Collect the links and areas (metadata) where the text was found
#         doc_info = []
#         for doc in retrieved_docs:
#             page_number = doc.metadata.get('page', 'N/A')
#             doc_link = doc.metadata.get('source', 'N/A')
#             doc_info.append(DocumentInfo(
#                 page=str(page_number),
#                 link=doc_link,
#                 snippet=doc.page_content
#             ))
        
#         # Combine the content of the retrieved documents
#         context = "\n\n".join([doc.page_content for doc in retrieved_docs])
        
#         # Prepare the prompt with the retrieved context
#         formatted_prompt = prompt.format(context=context, question=query.question)
        
#         # Generate the response using Groq API
#         response = llm.invoke(formatted_prompt)
        
#         # Extract the content from the AIMessage
#         answer = response.content if hasattr(response, 'content') else str(response)
        
#         return Response(answer=answer, retrieved_documents=doc_info)
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))


# if __name__ == "__main__":
#     import uvicorn
#     uvicorn.run(app, host="0.0.0.0", port=8000)

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List
import os
import re
from dotenv import load_dotenv
from langchain_community.embeddings import OllamaEmbeddings
from langchain_chroma import Chroma
from langchain.prompts import ChatPromptTemplate
from langchain_groq import ChatGroq
from langchain.retrievers import ContextualCompressionRetriever
from langchain.retrievers.document_compressors import LLMChainExtractor

app = FastAPI()
load_dotenv()

groq_api_key = os.getenv("GROQ_API_KEY")

# Load vector DB
def load_vector_db(path):
    embeddings = OllamaEmbeddings(model="nomic-embed-text")
    return Chroma(persist_directory=path, embedding_function=embeddings)

vector_db = load_vector_db("vector_db")
llm = ChatGroq(groq_api_key=groq_api_key, model="llama3-8b-8192")
compressor = LLMChainExtractor.from_llm(llm)
compression_retriever = ContextualCompressionRetriever(
    base_compressor=compressor,
    base_retriever=vector_db.as_retriever(search_kwargs={"k": 5})
)

# ---------- Prompts ----------
QNA_PROMPT = ChatPromptTemplate.from_template("""
Answer the question based ONLY on the following context:
{context}
Question: {question}
""")

QUIZ_PROMPT = """
You are an NCERT-based quiz generator. Based on the passage below, generate EXACTLY {num} multiple-choice questions.

Each question should follow this strict format:

1) Question text?
A) Option 1  
B) Option 2  
*C) Correct Option  
D) Option 4  
Explanation: Short explanation here.

Important:
- Only one option should be marked with a '*' as correct.
- Each question must have 4 options.
- Provide a clear explanation line starting with 'Explanation:' after each question.

Passage:
\"\"\"
{context}
\"\"\"
"""

# ---------- Models ----------
class Query(BaseModel):
    question: str

class DocumentInfo(BaseModel):
    page: str
    link: str
    snippet: str

class QnAResponse(BaseModel):
    answer: str
    retrieved_documents: List[DocumentInfo]

class QuizRequest(BaseModel):
    chapter: str
    num_questions: int = 5

@app.post("/ask", response_model=QnAResponse)
async def ask_question(query: Query):
    try:
        docs = compression_retriever.get_relevant_documents(query.question)
        context = "\n\n".join([doc.page_content for doc in docs])
        metadata = [
            DocumentInfo(
                page=str(doc.metadata.get("page", "N/A")),
                link=doc.metadata.get("source", "N/A"),
                snippet=doc.page_content
            )
            for doc in docs
        ]
        formatted = QNA_PROMPT.format(context=context, question=query.question)
        response = llm.invoke(formatted)
        return QnAResponse(
            answer=response.content if hasattr(response, 'content') else str(response),
            retrieved_documents=metadata
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/generate_quiz")
def generate_quiz(payload: QuizRequest):
    try:
        docs = vector_db.similarity_search(payload.chapter, k=1)
        context = docs[0].page_content
        prompt = QUIZ_PROMPT.format(context=context, num=payload.num_questions)

        response = llm.invoke(prompt)
        raw = response.content if hasattr(response, 'content') else str(response)
        print("\n[DEBUG] Raw quiz output:\n", raw)

        quiz = parse_questions(raw)
        return {"quiz": quiz[:payload.num_questions]}  # Trim to N
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


def parse_questions(raw_text: str):
    blocks = re.split(r"\n(?=\d+\))", raw_text.strip())
    questions = []

    for block in blocks:
        lines = block.strip().split("\n")
        if len(lines) < 6:
            continue

        question = lines[0].strip()
        options = []
        answer = ""
        explanation = ""

        for line in lines[1:5]:
            if line.startswith("*"):
                text = line[1:].strip()[2:].strip()  # Remove A) or B)
                options.append(text)
                answer = text
            else:
                options.append(line[2:].strip())

        for line in lines[5:]:
            if line.lower().startswith("explanation:"):
                explanation = line.split("Explanation:", 1)[-1].strip()
                break

        if len(options) == 4 and answer:
            questions.append({
                "question": question,
                "options": options,
                "answer": answer,
                "explanation": explanation
            })

    return questions
