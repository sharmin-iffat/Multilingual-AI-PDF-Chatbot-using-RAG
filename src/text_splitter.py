

from langchain_text_splitters import RecursiveCharacterTextSplitter

def split_text(docs):

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=300,
        chunk_overlap=50
    )

    chunks = splitter.split_documents(docs)

    return chunks