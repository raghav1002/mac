"""
Avatar endpoints
"""

import uuid
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.database import get_db
from app.db.models import User, Persona, AvatarConfig
from app.core.security import get_current_user
from app.api.schemas import (
    AvatarCreate,
    AvatarResponse,
    AvatarGenerateRequest,
)

router = APIRouter()


@router.get("/{persona_id}/avatars", response_model=list[AvatarResponse])
async def list_avatars(
    persona_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List avatars for a persona"""
    persona = await Persona.get(db, persona_id)
    if not persona or persona.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Persona not found")
    
    avatars = await AvatarConfig.get_by_persona(db, persona_id)
    return avatars


@router.post("/{persona_id}/avatars", response_model=AvatarResponse)
async def create_avatar(
    persona_id: str,
    data: AvatarCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create an avatar configuration"""
    persona = await Persona.get(db, persona_id)
    if not persona or persona.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Persona not found")
    
    avatar = AvatarConfig(
        id=str(uuid.uuid4()),
        persona_id=persona_id,
        image_url=data.image_url,
        provider="d-id",
        style=data.style,
    )
    
    db.add(avatar)
    await db.commit()
    await db.refresh(avatar)
    
    return avatar


@router.delete("/{persona_id}/avatars/{avatar_id}", status_code=204)
async def delete_avatar(
    persona_id: str,
    avatar_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete an avatar"""
    avatar = await AvatarConfig.get(db, avatar_id)
    if not avatar or avatar.persona_id != persona_id:
        raise HTTPException(status_code=404, detail="Avatar not found")
    
    await db.delete(avatar)
    await db.commit()
    
    return None


@router.post("/{persona_id}/avatars/generate", response_model=AvatarResponse)
async def generate_ai_avatar(
    persona_id: str,
    data: AvatarGenerateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Generate an AI avatar for a persona using DALL-E and D-ID"""
    persona = await Persona.get(db, persona_id)
    if not persona or persona.user_id != current_user.id:
        raise HTTPException(status_code=404, detail="Persona not found")
    
    try:
        # Generate avatar image using OpenAI DALL-E
        from app.services.openai_service import OpenAIService
        openai_service = OpenAIService()
        
        # Build prompt from persona data
        prompt = f"A photorealistic portrait of {persona.title}, "
        if persona.description:
            prompt += f"{persona.description}. "
        prompt += f"{data.style} style, high quality, professional photography, looking straight at the camera, neutral expression"
        
        # Generate image
        image_url = await openai_service.generate_image(
            prompt=prompt,
            size=data.size or "1024x1024"
        )
        
        if not image_url:
            raise HTTPException(status_code=500, detail="Failed to generate avatar image")
        
        # Create avatar config
        avatar = AvatarConfig(
            id=str(uuid.uuid4()),
            persona_id=persona_id,
            image_url=image_url,
            provider="d-id",
            style=data.style,
        )
        
        db.add(avatar)
        await db.commit()
        await db.refresh(avatar)
        
        return avatar
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate avatar: {str(e)}")
