#!/usr/bin/env python3

import asyncio
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker
from sqlalchemy import select
from models import User, Base
from auth import AuthService
import uuid

async def create_default_user():
    engine = create_async_engine('sqlite+aiosqlite:///./proposal_agent.db')
    
    # Create all tables
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    
    async with async_session() as session:
        # Check if user already exists
        result = await session.execute(select(User).where(User.email == 'test@example.com'))
        existing_user = result.scalar_one_or_none()
        
        if existing_user:
            print('✅ Default user already exists')
            print('📧 Email: test@example.com')
            print('🔐 Password: password123')
        else:
            # Create default user
            auth_service = AuthService()
            hashed_password = auth_service.get_password_hash('password123')
            default_user = User(
                id=str(uuid.uuid4()),
                email='test@example.com',
                full_name='Test User',
                password_hash=hashed_password,
                location='New York, USA',
                experience_years=5,
                hourly_rate_min=25,
                hourly_rate_max=100,
                bio='I am a full-stack developer with 5 years of experience in web development.'
            )
            
            session.add(default_user)
            await session.commit()
            print('✅ Default user created successfully!')
            print('📧 Email: test@example.com')
            print('🔐 Password: password123')
    
    await engine.dispose()

if __name__ == "__main__":
    asyncio.run(create_default_user())