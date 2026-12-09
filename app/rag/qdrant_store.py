"""Optional Qdrant persistence adapter. Activate with QDRANT_URL and RAG_USE_OLLAMA_EMBEDDINGS=true."""
import os
class QdrantVectorStore:
    def __init__(self,dimension):
        from qdrant_client import QdrantClient, models
        self.models=models; self.collection=os.getenv('QDRANT_COLLECTION','enterprise_knowledge')
        self.client=QdrantClient(url=os.environ['QDRANT_URL'],api_key=os.getenv('QDRANT_API_KEY') or None)
        if not self.client.collection_exists(self.collection):
            self.client.create_collection(collection_name=self.collection,vectors_config=models.VectorParams(size=dimension,distance=models.Distance.COSINE))
    def upsert(self,chunks,vectors):
        points=[]
        for idx,(chunk,vector) in enumerate(zip(chunks,vectors)):
            if vector: points.append(self.models.PointStruct(id=idx,vector=vector,payload=chunk))
        if points: self.client.upsert(collection_name=self.collection,points=points)
    def search(self,vector,limit):
        result=self.client.query_points(collection_name=self.collection,query=vector,limit=limit,with_payload=True)
        return [(int(point.id),float(point.score)) for point in result.points]
