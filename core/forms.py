def submitted_data(request):
    """Пустой POST тоже должен показывать ошибки обязательных полей."""
    return request.POST if request.method == "POST" else None
