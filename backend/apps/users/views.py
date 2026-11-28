"""用户接口：注册/登录/刷新/登出、个人资料、评分、评论、收藏。

路由（统一 ``/api/`` 前缀）：

- ``POST /api/auth/register/``、``POST /api/auth/login/``、``POST /api/auth/refresh/``
- ``GET|PATCH /api/me/``、``GET /api/me/summary/``
- ``/api/ratings/``、``/api/comments/``、``/api/favorites/``
"""

from __future__ import annotations

from typing import Any

from django.db.models import Avg, QuerySet
from drf_spectacular.utils import extend_schema
from rest_framework import generics, mixins, status, viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import SAFE_METHODS, AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.users.models import Comment, Favorite, Rating
from apps.users.serializers import (
    CommentSerializer,
    FavoriteSerializer,
    LoginSerializer,
    MeSummarySerializer,
    RatingSerializer,
    RegisterSerializer,
    UserSerializer,
)
from config.pagination import StandardPagination


# --------------------------------------------------------------------------- 认证
class RegisterView(generics.CreateAPIView):
    """注册：创建用户后直接签发 JWT，前端注册完即可进入已登录态。"""

    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]

    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "user": UserSerializer(user).data,
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(TokenObtainPairView):
    """登录：返回 access/refresh + user。"""

    serializer_class = LoginSerializer


class RefreshView(TokenRefreshView):
    """刷新 access token。"""


class LogoutView(generics.GenericAPIView):
    """登出：JWT 无状态，服务端不保存会话，前端丢弃本地 token 即可。

    若后续启用 ``token_blacklist``，在此把 refresh token 加入黑名单。
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses={204: None}, description="登出（前端丢弃本地 token 即可）")
    def post(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        return Response(status=status.HTTP_204_NO_CONTENT)


# --------------------------------------------------------------------------- 个人资料
class MeView(generics.RetrieveUpdateAPIView):
    """当前用户资料：GET 读取，PATCH 更新昵称/头像/简介/邮箱。"""

    permission_classes = [IsAuthenticated]
    serializer_class = UserSerializer

    def get_object(self) -> Any:
        return self.request.user


class MeSummaryView(generics.GenericAPIView):
    """个人中心统计卡：评分/收藏/评论数量与平均打分。"""

    permission_classes = [IsAuthenticated]
    serializer_class = MeSummarySerializer

    @extend_schema(responses=MeSummarySerializer, description="个人中心统计")
    def get(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        user = request.user
        avg = Rating.objects.filter(user=user).aggregate(value=Avg("score"))["value"]
        return Response(
            {
                "rating_count": Rating.objects.filter(user=user).count(),
                "favorite_count": Favorite.objects.filter(user=user).count(),
                "comment_count": Comment.objects.filter(user=user).count(),
                "avg_score": round(float(avg or 0), 2),
            }
        )


# --------------------------------------------------------------------------- 评分
class RatingViewSet(viewsets.ModelViewSet):
    """评分接口，作用范围仅限当前用户自己的评分记录。

    - ``POST /api/ratings/``：新建或改分（upsert，改分返回 200）
    - ``GET /api/ratings/?book=<id>``：取自己在某本书上的评分
    """

    serializer_class = RatingSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = StandardPagination
    # 供 swagger 推导路径参数类型（实际过滤在 get_queryset）
    queryset = Rating.objects.all()

    def get_queryset(self) -> QuerySet[Rating]:
        user = getattr(self.request, "user", None)
        if user is None or not user.is_authenticated:
            return Rating.objects.none()
        queryset = Rating.objects.select_related("book", "book__category").filter(user=user)
        book_id = self.request.query_params.get("book")
        if book_id and str(book_id).isdigit():
            queryset = queryset.filter(book_id=int(book_id))
        return queryset

    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        """upsert 语义：新建 201，改分 200。"""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        instance = serializer.save()
        code = status.HTTP_201_CREATED if getattr(serializer, "_created", True) else status.HTTP_200_OK
        return Response(self.get_serializer(instance).data, status=code)


# --------------------------------------------------------------------------- 评论
class CommentViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """评论接口：读公开，写需登录，只能删自己的评论。

    - ``GET /api/comments/?book=<id>`` 图书评论列表
    - ``GET /api/comments/?mine=1`` 我的评论
    """

    serializer_class = CommentSerializer
    pagination_class = StandardPagination

    def get_permissions(self) -> list[Any]:
        if self.request.method in SAFE_METHODS:
            return [AllowAny()]
        return [IsAuthenticated()]

    def get_queryset(self) -> QuerySet[Comment]:
        queryset = Comment.objects.select_related("user", "book", "book__category")
        book_id = self.request.query_params.get("book")
        if book_id and str(book_id).isdigit():
            queryset = queryset.filter(book_id=int(book_id))
        if self.request.query_params.get("mine") in {"1", "true", "True"}:
            user = getattr(self.request, "user", None)
            queryset = queryset.filter(user=user) if user and user.is_authenticated else queryset.none()
        return queryset

    def destroy(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        """删除自己的评论；管理员可删任意评论。"""
        instance: Comment = self.get_object()
        if instance.user_id != request.user.id and not request.user.is_staff:
            raise PermissionDenied("只能删除自己的评论")
        instance.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# --------------------------------------------------------------------------- 收藏
class FavoriteViewSet(
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    """收藏接口，用 ``book_id`` 作路径参数（一个用户对一本书只有一条记录）。

    - ``GET /api/favorites/`` 我的收藏
    - ``POST /api/favorites/`` ``{"book_id": 3}`` 收藏（幂等）
    - ``DELETE /api/favorites/{book_id}/`` 取消收藏（幂等）
    """

    serializer_class = FavoriteSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = StandardPagination
    lookup_field = "book_id"
    lookup_url_kwarg = "book_id"
    lookup_value_regex = r"\d+"
    # 供 swagger 推导路径参数类型（实际过滤在 get_queryset）
    queryset = Favorite.objects.all()

    def get_queryset(self) -> QuerySet[Favorite]:
        user = getattr(self.request, "user", None)
        if user is None or not user.is_authenticated:
            return Favorite.objects.none()
        return Favorite.objects.select_related("book", "book__category").filter(user=user)

    def destroy(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        """取消收藏：未收藏也返回 204，方便前端无脑调用。"""
        book_id = kwargs.get("book_id")
        Favorite.objects.filter(user=request.user, book_id=book_id).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
