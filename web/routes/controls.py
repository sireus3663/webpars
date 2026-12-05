from fastapi import APIRouter, Request

router = APIRouter()

@router.get("/")
def controls(request: Request): #контролс - это хом страница
    server = request.app.state.server
    return server.templates.TemplateResponse(
        request=request,
        name="control.html",
        context={
            "title": "Мой сайт",
            "username": "Разработчик"
        }
    )