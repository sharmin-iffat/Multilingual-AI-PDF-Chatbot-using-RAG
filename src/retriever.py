# def get_retriever(vectorstore):

#     retriever = vectorstore.as_retriever(
#         search_type="similarity",
#         search_kwargs={"k": 5}
#     )

#     return retriever

def get_retriever(vectorstore):

    retriever = vectorstore.as_retriever(
        search_type="mmr",
        search_kwargs={"k": 5}
    )

    return retriever