from fastapi import FastAPI
from .database import engine, Base
from .routers import tag_router, resource_router, search_router, recommend_router

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Tag Manager API", version="1.0.0")

app.include_router(tag_router.router)
app.include_router(resource_router.router)
app.include_router(search_router.router)
app.include_router(recommend_router.router)


@app.get("/")
def root():
    return {"message": "Tag Manager API is running", "docs": "/docs"}
