from fastapi import FastAPI,HTTPException,File,UploadFile,Form,Depends
from app.schemas import PostCreate
from app.db import Post,create_db_and_tables,get_async_session
from sqlalchemy.ext.asyncio import AsyncSession
from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app:FastAPI):
    await create_db_and_tables()
    yield


app=FastAPI(lifespan=lifespan)

posts=[]

@app.get("/hello-world")
def helloWorld():
    return {"message":"hello world"}

@app.get("/posts")
def getPosts() -> list[PostCreate]:
    if len(posts) == 0:
        raise HTTPException(status_code=404,detail="No posts found")
    return posts


@app.get("/posts/{id}")
def getSinglePost(id:int) -> PostCreate:
    try:
        post=posts[id]
        if not post:
            raise HTTPException(status_code=404,detail="post not found")
        return post
    except IndexError:
        raise HTTPException(status_code=404,detail="post not found")
    

@app.post("/posts")
def createPost(post:PostCreate) -> PostCreate:
    posts.append(post)
    return post

@app.delete("/posts/{id}")
def deletePost(id:int):
    try:
        posts.pop(id)
        return {"message":"post deleted successfully"}
    except IndexError:
        raise HTTPException(status_code=404,detail="post not found")
