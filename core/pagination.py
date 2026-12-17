from django.core.paginator import Paginator
from rest_framework.pagination import PageNumberPagination

from .constants import HTML_PAGE_SIZE


class StandardResultsSetPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 100


def paginate(request, queryset):
    return Paginator(queryset, HTML_PAGE_SIZE).get_page(request.GET.get("page"))
