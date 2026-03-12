from zoneinfo import ZoneInfo
import requests
import httpx
import re
from typing import Optional
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from sqlalchemy.orm import Session,joinedload
from models.GrafanaAlert import GrafanaAlert
from schemas import PaginatedResponseSchemas
from models.ConsManager import ConsultingManager
from models.ProjExperience import ProjectExperience
from schemas.ProjManagerSchema import ImportResult, ProjectExperienceCreate, ProjectExperienceResponse, ProjectExperienceUpdate
from database import get_db
from fastapi.responses import StreamingResponse
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment
from io import BytesIO
from datetime import datetime


router = APIRouter()
from sqlalchemy import func, or_

@router.get("/", response_model=PaginatedResponseSchemas.PaginatedResponse[ProjectExperienceResponse])
def get_experiences(
    skip: int = 0,
    limit: int = 10,
    search: Optional[str] = None,
    sortBy : Optional[str]= ProjectExperience.project_name,
    orderBy : Optional[str]= "desc",
    db: Session = Depends(get_db)
):
    query = db.query(ProjectExperience).options(joinedload(ProjectExperience.consulting_manager))
    
    if search:
        search_filter = f"%{search}%"
        query = query.filter(
            or_(
                ProjectExperience.project_name.ilike(search_filter),
                ProjectExperience.no_sales_order.ilike(search_filter),
                ProjectExperience.customer_name.ilike(search_filter),
                ProjectExperience.project_year.ilike(search_filter),
                ProjectExperience.category.ilike(search_filter),
                # To search in the related consulting_manager name:
                ProjectExperience.consulting_manager.has(
                    ConsultingManager.name.ilike(search_filter)
                )
            )
        )

    data_sorted= getattr(ProjectExperience, sortBy,ProjectExperience.project_name )
    
    if orderBy == "asc":
        query = query.order_by(data_sorted.asc())
    else:
        query = query.order_by(data_sorted.desc())

    total = query.count()
    experiences = query.offset(skip).limit(limit).all()
    
    data = [
        {
            **exp.__dict__,
            "consulting_manager_name": exp.consulting_manager.name if exp.consulting_manager else None
        }
        for exp in experiences
    ]
    
    return PaginatedResponseSchemas.PaginatedResponse(data=data, total=total)


@router.post("/grafana/alert", status_code=200)
async def grafana_alert_catcher(payload: GrafanaAlert, to : str = "6289670132949-1565827904@g.us" , a : str =  "CXkHaNBBOLkUiQGG" ):
    """
    Receives Grafana webhook alerts and forwards them to WhatsApp via MaxChat
    """

    print(f"[{datetime.utcnow()}] Received Grafana webhook")
    
    if not payload.alerts:
        print("No alerts in payload")
        return {"status": "ignored", "reason": "no alerts"}

    alert = payload.alerts[0]  

    labels = alert.get("labels", {})
    annotations = alert.get("annotations", {})

    alert_name = labels.get("alertname", "UNKNOWN_ALERT")
    instance = labels.get("instance", "unknown")
    summary = annotations.get("summary", "No summary provided")

    status_text = payload.status.upper()
    now = datetime.now(ZoneInfo("Asia/Jakarta")).strftime("%Y-%m-%d %H:%M:%S WIB")
    message = (
        f"🚨 *ALERT: {alert_name}*\n"
        f"🖥 Instance: {instance}\n"
        f"📊 Status: {status_text}\n"
        f"📝 {summary}\n"
        f"⏰ {now}"
    )

    maxchat_payload = {
        "to": to,
        "type": "text",
        "text": message,
        "access_token": a
    }

    try:
        async with httpx.AsyncClient() as client:
            res = await client.get(
                "https://core.maxchat.id/mii-project/api/send",
                params=maxchat_payload,
                headers={"Authorization": f"Bearer {a}"},
                timeout=30.0
            )
            res.raise_for_status()
            
            response_data = res.json()
            
            if response_data.get("status") == "error":
                error_msg = response_data.get("message", "Unknown error from MaxChat")
                print(f"MaxChat API error: {error_msg}")
                return {"status": "error", "message": f"MaxChat error: {error_msg}"}
            
            msg_status = response_data.get("status", "unknown")
            msg_id = response_data.get("id", "no-id")
            print(f"Message queued successfully: {msg_id} (status: {msg_status})")
            
    except httpx.HTTPStatusError as e:
        print(f"HTTP error: {e.response.status_code} - {e.response.text}")
        return {"status": "error", "message": f"HTTP {e.response.status_code}"}
    except ValueError as e:  # JSON parsing error
        print(f"Invalid JSON response: {res.text}")
        return {"status": "error", "message": "Invalid response from MaxChat"}
    except Exception as e:
        print(f"Unexpected error: {type(e).__name__} - {str(e)}")
        return {"status": "error", "message": str(e) or "Unknown error"}

    return {"status": "sent", "alert": alert_name, "message_id": response_data.get("id")}


@router.post("/", response_model=ProjectExperienceResponse)
def create_experience(
    data: ProjectExperienceCreate,
    db: Session = Depends(get_db), 
):
    new_project = ProjectExperience(**data.dict())
    db.add(new_project)
    db.commit()
    db.refresh(new_project)
    
    # Get manager name
    manager_name = None
    if new_project.consulting_manager_id:
        manager = db.query(ConsultingManager).filter(
            ConsultingManager.id == new_project.consulting_manager_id
        ).first()
        manager_name = manager.name if manager else None
    
    return ProjectExperienceResponse(
        **new_project.__dict__,
        consulting_manager_name=manager_name
    )
    
@router.post("/import-excel")
async def import_excel(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """
    Import project experiences from Excel file
    Expected columns: ProjectName, SONumber, PlantStart, CustomerName, ProjectManager, ProductType
    """
    
    if not file.filename.endswith(('.xlsx', '.xls')):
        raise HTTPException(400, "Only Excel files (.xlsx, .xls) are allowed")
    
    try:
        contents = await file.read()
        wb = load_workbook(BytesIO(contents))
        ws = wb.active
        
        headers = [cell.value for cell in ws[1]]
        
        required_columns = ["ProjectName", "SONumber", "PlantStart", "CustomerName", "ProjectManager", "ProductType"]
        missing_columns = [col for col in required_columns if col not in headers]
        
        if missing_columns:
            raise HTTPException(400, f"Missing required columns: {', '.join(missing_columns)}")
        
        # Get column indices
        col_indices = {header: idx for idx, header in enumerate(headers)}
        
        # Track import results
        success_count = 0
        failed_records = []
        skipped_duplicates = []
        
        # Process each row (skip header)
        for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            try:
                # Extract values
                project_name = row[col_indices["ProjectName"]]
                plant_start = row[col_indices["PlantStart"]]
                customer_name = row[col_indices["CustomerName"]]
                project_manager_name = row[col_indices["ProjectManager"]]
                
                
                so_number_raw = row[col_indices["SONumber"]]
                if so_number_raw is None:
                    continue
                    
                so_number = str(so_number_raw).replace(",", "").strip()
                product_type = str(row[col_indices["ProductType"]]).rstrip(', ') if row[col_indices["ProductType"]] else ""

                if not project_name or not so_number:
                    continue

                existing_project = db.query(ProjectExperience).filter(
                    func.lower(func.trim(ProjectExperience.no_sales_order)) == so_number.lower()
                ).first()

                if existing_project:
                    skipped_duplicates.append({
                        "row": row_idx,
                        "so_number": so_number,
                        "reason": "Duplicate SO Number already exists in database"
                    })
                    continue
                
                project_year = None
                if plant_start:
                    year_match = re.search(r'\b(20\d{2}|19\d{2})\b', str(plant_start))
                    if year_match:
                        project_year = year_match.group(1)
                    else:
                        failed_records.append({
                            "row": row_idx,
                            "reason": f"Invalid year format in plantStart: {plant_start}"
                        })
                        continue
                
                if not project_year:
                    failed_records.append({
                        "row": row_idx,
                        "reason": "plantStart field is empty or invalid"
                    })
                    continue
                
                consulting_manager_id = None
                if project_manager_name:
                    manager = db.query(ConsultingManager).filter(
                        ConsultingManager.name == str(project_manager_name).strip()
                    ).first()
                    
                    if not manager:
                        failed_records.append({
                            "row": row_idx,
                            "reason": f"Consulting manager not found: {project_manager_name}"
                        })
                        continue
                    
                    consulting_manager_id = manager.id
                
                new_project = ProjectExperience(
                    no_sales_order=so_number,
                    customer_name=str(customer_name).strip() if customer_name else "",
                    project_name=str(project_name).strip(),
                    project_year=project_year,
                    category=product_type,
                    consulting_manager_id=consulting_manager_id
                )
                
                db.add(new_project)
                success_count += 1
                
            except Exception as e:
                failed_records.append({
                    "row": row_idx,
                    "reason": str(e)
                })
        
        # Commit all successful records
        try:
            db.commit()
        except Exception as e:
            db.rollback()
            raise HTTPException(500, f"Database error: {str(e)}")
        
        isSuccess = len(failed_records) < 1
        
        response_data = {
            "success": isSuccess,
            "successful_imports": success_count,
            "failed_imports": len(failed_records),
            "skipped_duplicates": len(skipped_duplicates),
            "failed_records": failed_records,
            "duplicate_records": skipped_duplicates,
            "message": f"Successfully imported {success_count} records. Failed: {len(failed_records)}. Skipped duplicates: {len(skipped_duplicates)}"
        }
        
        if not isSuccess:
            raise HTTPException(400, response_data)
            
        return response_data
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"Error processing Excel file: {str(e)}")



@router.get("/export/xlsx")
def export_to_xlsx(
    search: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Export all project experiences to XLSX file"""
    
    # Query all data
    query = (
        db.query(ProjectExperience)
        .options(joinedload(ProjectExperience.consulting_manager))
    )
    
    if search:
        query = query.filter(ProjectExperience.project_name.ilike(f"%{search}%"))
    
    results = query.all()
    
    # Create workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Project Experiences"
    
    # Define headers
    headers = [
        "ID",
        "No Sales Order",
        "Customer Name",
        "Project Name",
        "Project Year",
        "Category",
        "Consulting Manager"
    ]
    
    # Style for headers
    header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
    header_font = Font(bold=True, color="FFFFFF")
    header_alignment = Alignment(horizontal="center", vertical="center")
    
    # Write headers
    for col, header in enumerate(headers, start=1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = header_alignment
    
    # Write data
    for row_idx, record in enumerate(results, start=2):
        ws.cell(row=row_idx, column=1, value=record.id)
        ws.cell(row=row_idx, column=2, value=record.no_sales_order)
        ws.cell(row=row_idx, column=3, value=record.customer_name)
        ws.cell(row=row_idx, column=4, value=record.project_name)
        ws.cell(row=row_idx, column=5, value=record.project_year)
        ws.cell(row=row_idx, column=6, value=record.category)
        ws.cell(row=row_idx, column=7, value=record.consulting_manager.name if record.consulting_manager else "")
    
    # Auto-adjust column widths
    for column in ws.columns:
        max_length = 0
        column_letter = column[0].column_letter
        for cell in column:
            try:
                if len(str(cell.value)) > max_length:
                    max_length = len(str(cell.value))
            except:
                pass
        adjusted_width = min(max_length + 2, 50)
        ws.column_dimensions[column_letter].width = adjusted_width
    
    # Save to BytesIO
    output = BytesIO()
    wb.save(output)
    output.seek(0)
    
    # Generate filename with timestamp
    filename = f"project_experiences_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
    
    # Return as streaming response
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )

@router.put("/{project_id}", response_model=ProjectExperienceResponse)
def update_project_experience(
    project_id: int,
    data: ProjectExperienceUpdate,
    db: Session = Depends(get_db)
):
    project = db.query(ProjectExperience).filter_by(id=project_id).first()
    if not project:
        raise HTTPException(404, "Project experience not found")

    if data.consulting_manager_id:
        manager = db.query(ConsultingManager).filter_by(id=data.consulting_manager_id).first()
        if not manager:
            raise HTTPException(404, "Consulting manager does not exist")

        project.consulting_manager_id = data.consulting_manager_id

    db.commit()
    db.refresh(project)
    return project


# Delete project
@router.delete("/{project_id}")
def delete_experience(project_id: int, db: Session = Depends(get_db)):
    proj = db.query(ProjectExperience).filter_by(id=project_id).first()
    if not proj:
        raise HTTPException(404, "Project experience not found")

    db.delete(proj)
    db.commit()
    return {"message": "Deleted successfully"}
