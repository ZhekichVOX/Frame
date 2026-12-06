from datetime import date

from django.shortcuts import render

import roster
from utils import get_academic_year


def index(request):
    today = date.today()
    return render(request, "homepage/index.html", {
        **roster.dashboard(), "today": today, "academic_year": get_academic_year(today),
    })


def page_not_found(request, exception):
    return render(request, "404.html", status=404)

