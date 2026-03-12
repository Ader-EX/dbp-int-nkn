# from typing import Optional
# from zoneinfo import ZoneInfo
# from fastapi import APIRouter, Depends, HTTPException
# from fastapi.params import Param
# # import httpx
# from sqlalchemy.orm import Session
# from sqlalchemy import func, case
# from models.GrafanaAlert import GrafanaAlert, MaxChatAccounts
# from schemas.MaxChatSchema import MaxChatAccountCreate, MaxChatAccountResponse, MaxChatAccountUpdate
# from schemas.PaginatedResponseSchemas import PaginatedResponse
# from database import get_db
# from datetime import datetime

# router = APIRouter()

# @router.post("/", response_model=MaxChatAccountResponse)
# def create_account(data: MaxChatAccountCreate, db: Session = Depends(get_db)):
#     """Create a new MaxChat account"""
    
#     existing = db.query(MaxChatAccounts).filter_by(maxchat_url=data.maxchat_url).first()
#     if existing:
#         raise HTTPException(400, "MaxChat URL already exists")
    
#     new_account = MaxChatAccounts(**data.dict())
#     db.add(new_account)
#     db.commit()
#     db.refresh(new_account)
#     return new_account

# @router.get("/", response_model=PaginatedResponse[MaxChatAccountResponse])
# def get_accounts(
#     skip: int = 0,
#     limit: int = 10,
#     search: Optional[str] = None,
#     db: Session = Depends(get_db)
# ):
#     query = db.query(MaxChatAccounts)
    
#     if search:
#         search_filter = f"%{search}%"
#         query = query.filter(
#             (MaxChatAccounts.name.ilike(search_filter)) |
#             (MaxChatAccounts.maxchat_url.ilike(search_filter))
#         )
    
#     total = query.count()
#     data = query.order_by(MaxChatAccounts.last_used_at.asc()).offset(skip).limit(limit).all()
    
#     return PaginatedResponse(data=data, total=total)


# @router.post("/alert", status_code=200)
# async def grafana_alert_catcher(
#     payload: GrafanaAlert,
#     to: str = "6289670132949-1565827904@g.us",
#     db: Session = Depends(get_db)
# ):
#     print(f"[{datetime.utcnow()}] Received Grafana webhook")
    
#     account = db.query(MaxChatAccounts).order_by(
#     case(
#         (MaxChatAccounts.last_used_at.is_(None), 0),
#         else_=1
#     ),
#     MaxChatAccounts.last_used_at.asc()
#     ).first()
    
#     if not account:
#         print("No MaxChat accounts available")
#         raise HTTPException(503, "No MaxChat accounts configured")
    
#     account.last_used_at = datetime.now()
#     db.commit()
    
#     print(f"Using MaxChat account: {account.name} ({account.maxchat_url})")
    
#     if not payload.alerts:
#         print("No alerts in payload")
#         return {"status": "ignored", "reason": "no alerts"}
    
#     alert = payload.alerts[0]  
#     labels = alert.get("labels", {})
#     annotations = alert.get("annotations", {})
    
#     alert_name = labels.get("alertname", "UNKNOWN_ALERT")
#     instance = labels.get("instance", "unknown")
#     summary = annotations.get("summary", "No summary provided")
#     status_text = payload.status.upper()
#     now = datetime.now(ZoneInfo("Asia/Jakarta")).strftime("%Y-%m-%d %H:%M:%S WIB")
    
#     message = (
#         f"🚨 *ALERT: {alert_name}*\n"
#         f"==================================\n"
#         f"🖥 Instance: {instance}\n"
#         f"📊 Status: {status_text}\n"
#         f"📝 {summary}\n"
#         f"⏰ {now}"
#     )
    
#     try:
#         async with httpx.AsyncClient() as client:
#             res = await client.get(
#                 f"{account.maxchat_url}/api/send",
#                 params={
#                     "to": to,
#                     "type": "text",
#                     "text": message
#                 },
#                 headers={
#                     "Authorization": f"Bearer {account.access_token}"
#                 },
#                 timeout=30.0
#             )
#             res.raise_for_status()
            
#             response_data = res.json()
            
#             if response_data.get("status") == "error":
#                 error_msg = response_data.get("message", "Unknown error from MaxChat")
#                 print(f"MaxChat API error: {error_msg}")
#                 return {
#                     "status": "error",
#                     "message": f"MaxChat error: {error_msg}",
#                     "account_used": account.name
#                 }
            
#             msg_status = response_data.get("status", "unknown")
#             msg_id = response_data.get("id", "no-id")
#             print(f"Message sent successfully: {msg_id} (status: {msg_status})")
            
#             return {
#                 "status": "sent",
#                 "alert": alert_name,
#                 "message_id": msg_id,
#                 "account_used": account.name,
#                 "timestamp": now
#             }
            
#     except httpx.HTTPStatusError as e:
#         print(f"HTTP error: {e.response.status_code} - {e.response.text}")
#         return {
#             "status": "error",
#             "message": f"HTTP {e.response.status_code}: {e.response.text}",
#             "account_used": account.name
#         }
#     except ValueError as e:
#         print(f"Invalid JSON response: {str(e)}")
#         return {
#             "status": "error",
#             "message": "Invalid response from MaxChat",
#             "account_used": account.name
#         }
#     except Exception as e:
#         print(f"Unexpected error: {type(e).__name__} - {str(e)}")
#         return {
#             "status": "error",
#             "message": str(e) or "Unknown error",
#             "account_used": account.name
#         }


# @router.get("/next", response_model=MaxChatAccountResponse)
# def get_next_account(db: Session = Depends(get_db)):
#     """Get the next account in round-robin order (least recently used)"""
#     account = db.query(MaxChatAccounts).order_by(
#     case(
#         (MaxChatAccounts.last_used_at.is_(None), 0),
#         else_=1
#     ),
#     MaxChatAccounts.last_used_at.asc()
# ).first()
    
#     if not account:
#         raise HTTPException(404, "No MaxChat accounts available")
    
#     account.last_used_at = datetime.now()
#     db.commit()
#     db.refresh(account)
    
#     return account


# @router.get("/check/{account_id}")
# async def check_account_connection(
#     account_id: int,
#     db: Session = Depends(get_db)
# ):
#     account = db.query(MaxChatAccounts).filter_by(id=account_id).first()
    
#     if not account:
#         raise HTTPException(404, "MaxChat account not found")
    
#     try:
#         async with httpx.AsyncClient() as client:
#             res = await client.get(
#                 f"{account.maxchat_url}/api/ping",
#                 headers={
#                     "Authorization": f"Bearer {account.access_token}"
#                 },
#                 timeout=10.0
#             )
            
#             if res.status_code == 200:
#                 return {
#                     "account_id": account.id,
#                     "account_name": account.name,
#                     "status": "connected",
#                     "response": res.json()
#                 }
#             else:
#                 return {
#                     "account_id": account.id,
#                     "account_name": account.name,
#                     "status": "error",
#                     "error": f"HTTP {res.status_code}"
#                 }
                
#     except Exception as e:
#         return {
#             "account_id": account.id,
#             "account_name": account.name,
#             "status": "error",
#             "error": str(e)
#         }

# @router.get("/{account_id}", response_model=MaxChatAccountResponse)
# def get_account(account_id: int, db: Session = Depends(get_db)):
#     """Get a specific MaxChat account by ID"""
#     account = db.query(MaxChatAccounts).filter_by(id=account_id).first()
#     if not account:
#         raise HTTPException(404, "MaxChat account not found")
#     return account

# @router.put("/{account_id}", response_model=MaxChatAccountResponse)
# def update_account(
#     account_id: int,
#     data: MaxChatAccountUpdate,
#     db: Session = Depends(get_db)
# ):
#     """Update a MaxChat account"""
#     account = db.query(MaxChatAccounts).filter_by(id=account_id).first()
#     if not account:
#         raise HTTPException(404, "MaxChat account not found")
    
#     # Check if URL is being changed and if it already exists
#     if data.maxchat_url and data.maxchat_url != account.maxchat_url:
#         existing = db.query(MaxChatAccounts).filter_by(maxchat_url=data.maxchat_url).first()
#         if existing:
#             raise HTTPException(400, "MaxChat URL already exists")
    
#     # Update only provided fields
#     update_data = data.dict(exclude_unset=True)
#     for key, value in update_data.items():
#         setattr(account, key, value)
    
#     db.commit()
#     db.refresh(account)
#     return account

# @router.delete("/{account_id}")
# def delete_account(account_id: int, db: Session = Depends(get_db)):
#     """Delete a MaxChat account"""
#     account = db.query(MaxChatAccounts).filter_by(id=account_id).first()
#     if not account:
#         raise HTTPException(404, "MaxChat account not found")
    
#     db.delete(account)
#     db.commit()
#     return {"message": "MaxChat account deleted successfully"}