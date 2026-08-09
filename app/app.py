from fastapi import FastAPI,HTTPException,File,UploadFile,Form,Depends
from schemas import PostCreate,UserRead,UserCreate,UserUpdate
from db import Post,create_db_and_tables,get_async_session,User
from sqlalchemy.ext.asyncio import AsyncSession
from contextlib import asynccontextmanager
from sqlalchemy import select
# offline upload check this link
# https://chatgpt.com/share/6a76bf1d-5b4c-83ee-8e98-f73b255214da

from images import imagekit
import shutil
import os
import uuid
import tempfile
from users import auth_backend,current_active_user,fastapi_users


@asynccontextmanager
async def lifespan(app:FastAPI):
    await create_db_and_tables()
    yield


app=FastAPI(lifespan=lifespan)


app.include_router(fastapi_users.get_auth_router(auth_backend),prefix="/auth/jwt",tags=["auth"])
app.include_router(fastapi_users.get_register_router(UserRead,UserCreate),prefix="/auth",tags=["auth"])
app.include_router(fastapi_users.get_reset_password_router(),prefix="/auth",tags=["auth"])
app.include_router(fastapi_users.get_verify_router(UserRead),prefix="/auth",tags=["auth"])
app.include_router(fastapi_users.get_users_router(UserRead,UserUpdate),prefix="/users",tags=["users"])

@app.post("/upload")
async def upload_file(
    file:UploadFile = File(...),
    caption:str = Form(""),
    user:User=Depends(current_active_user),
    session:AsyncSession=Depends(get_async_session)
):

    temp_file_path=None

    try:
        with tempfile.NamedTemporaryFile(delete=False,suffix=os.path.splitext(file.filename)[1]) as temp_file:
            temp_file_path=temp_file.name
            shutil.copyfileobj(file.file,temp_file)
        with open(temp_file_path, "rb") as f:
            upload_result=imagekit.files.upload(
                file=f,
                file_name=file.filename,
                folder="/posts",
                tags=["backend-upload"]
            )
        if upload_result:
            post=Post(
                user_id=user.id,
                caption=caption,
                url=upload_result.url,
                file_type=upload_result.file_type,
                file_name=upload_result.name
            )

        session.add(post)
        await session.commit()
        await session.refresh(post)
        return post
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=str(e)
            )
    finally:
        if temp_file_path and os.path.exists(temp_file_path):
            os.unlink(temp_file_path)
        await file.close()
@app.get("/feed")
async def get_feed(
    session:AsyncSession=Depends(get_async_session),
    user:User=Depends(current_active_user),

):
    result = await session.execute(select(Post).order_by(Post.created_at.desc()))
    posts=[row[0] for row in result.all()]
    result=await session.execute(select(User))
    users = [row[0] for row in result.all() ]
    users_dict= {u.id:u.email for u in users}
    postData =[]
    for post in posts:
        postData.append({
            "id":str(post.id),
            "user_id":str(post.user_id),
            "caption":post.caption,
            "url":post.url,
            "file_type":post.file_type,
            "file_name":post.file_name,
            "created_at":post.created_at,
            "is_owner":post.user_id==user.id,
            "email": users_dict.get(post.user_id,"Unknown")
        })
    return {"posts":postData}

@app.delete("/posts/{post_id}")
async def delete_post(post_id:str,session:AsyncSession=Depends(get_async_session),
    user:User=Depends(current_active_user),
):
    try:
        post_uuid=uuid.UUID(post_id)
        result = await session.execute(select(Post).where(Post.id == post_uuid))
        post = result.scalars().first()
        if not post :
            raise HTTPException(status_code==404,detail="Post not found")
        if post.user_id != user.id:
            raise HTTPException(status_code==403,detail="You are not authorized to delete this post")
        await session.delete(post)
        await session.commit()

        return {"success":True,"message":"Post deleted successfully"}
    except Exception as e:
        raise HTTPException(status_code=500,detail=str(e))

