"""
Vercel Python runtime entrypoint for the FastAPI backend.

The Vercel backend project should use "backend" as its Root Directory. This file is the FastAPI production entrypoint.
"""
from app.main import app

