"""用户域序列化器：注册/登录/资料、评分、评论、收藏。"""

from __future__ import annotations

from typing import Any

from django.contrib.auth import get_user_model
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from apps.books.models import Book
from apps.books.serializers import BookBriefSerializer
from apps.users.models import Comment, Favorite, Rating

User = get_user_model()


# --------------------------------------------------------------------------- 用户
class MiniUserSerializer(serializers.ModelSerializer):
    """用户精简结构，用于评论作者等嵌套展示。"""

    display_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = ("id", "username", "display_name")


class UserSerializer(serializers.ModelSerializer):
    """当前用户信息（``/api/me/``）。"""

    display_name = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = (
            "id",
            "username",
            "nickname",
            "display_name",
            "avatar",
            "bio",
            "email",
            "is_staff",
            "date_joined",
        )
        read_only_fields = ("id", "username", "is_staff", "date_joined")


class RegisterSerializer(serializers.Serializer):
    """注册：用户名 + 密码，昵称/邮箱可选。"""

    username = serializers.CharField(max_length=150, help_text="登录名，全局唯一")
    password = serializers.CharField(
        write_only=True,
        min_length=6,
        max_length=64,
        style={"input_type": "password"},
        help_text="至少 6 位",
    )
    nickname = serializers.CharField(max_length=50, required=False, allow_blank=True, default="")
    email = serializers.EmailField(required=False, allow_blank=True, default="")

    def validate_username(self, value: str) -> str:
        """用户名大小写不敏感查重。"""
        if User.objects.filter(username__iexact=value).exists():
            raise serializers.ValidationError("该用户名已被注册")
        return value

    def create(self, validated_data: dict[str, Any]) -> Any:
        """创建普通用户（``is_staff=False``）。"""
        return User.objects.create_user(
            username=validated_data["username"],
            password=validated_data["password"],
            email=validated_data.get("email", ""),
            nickname=validated_data.get("nickname", ""),
        )


class LoginSerializer(TokenObtainPairSerializer):
    """登录：返回 access / refresh，并附带用户信息（省掉前端一次 /me 请求）。"""

    @classmethod
    def get_token(cls, user: Any) -> Any:
        token = super().get_token(user)
        token["username"] = user.username
        return token

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        data = super().validate(attrs)  # 内含 access / refresh
        data["user"] = UserSerializer(self.user).data
        return data


class MeSummarySerializer(serializers.Serializer):
    """个人中心统计（仅用于输出 / 文档）。"""

    rating_count = serializers.IntegerField(help_text="评分数量")
    favorite_count = serializers.IntegerField(help_text="收藏数量")
    comment_count = serializers.IntegerField(help_text="评论数量")
    avg_score = serializers.FloatField(help_text="平均打分")


# --------------------------------------------------------------------------- 评分
class RatingSerializer(serializers.ModelSerializer):
    """评分：写入用 ``book_id``，读取返回嵌套图书信息。

    语义为 upsert：同一个 ``(user, book)`` 再次提交视为改分，
    视图层据此返回 200（改分）或 201（新建）。
    """

    book_id = serializers.PrimaryKeyRelatedField(
        queryset=Book.objects.all(),
        source="book",
        write_only=True,
        help_text="被评分的图书 ID",
    )
    book = BookBriefSerializer(read_only=True)
    score = serializers.IntegerField(min_value=1, max_value=5, help_text="1-5 星")

    # 由 create() 写入，视图层用于区分 200/201
    _created: bool = True

    class Meta:
        model = Rating
        fields = ("id", "book", "book_id", "score", "created_at", "updated_at")
        read_only_fields = ("id", "created_at", "updated_at")

    def create(self, validated_data: dict[str, Any]) -> Rating:
        """按 ``(user, book)`` upsert，返回评分实例。"""
        user = self.context["request"].user
        rating, created = Rating.objects.update_or_create(
            user=user,
            book=validated_data["book"],
            defaults={"score": validated_data["score"]},
        )
        self._created = created
        return rating


# --------------------------------------------------------------------------- 评论
class CommentSerializer(serializers.ModelSerializer):
    """评论：正文最长 500 字，作者取自请求用户。"""

    book_id = serializers.PrimaryKeyRelatedField(
        queryset=Book.objects.all(),
        source="book",
        write_only=True,
        help_text="被评论的图书 ID",
    )
    book = BookBriefSerializer(read_only=True)
    user = MiniUserSerializer(read_only=True)
    content = serializers.CharField(max_length=500, allow_blank=False)

    class Meta:
        model = Comment
        fields = ("id", "book", "book_id", "user", "content", "created_at")
        read_only_fields = ("id", "user", "created_at")

    def create(self, validated_data: dict[str, Any]) -> Comment:
        user = self.context["request"].user
        return Comment.objects.create(
            user=user,
            book=validated_data["book"],
            content=validated_data["content"],
        )


# --------------------------------------------------------------------------- 收藏
class FavoriteSerializer(serializers.ModelSerializer):
    """收藏：``book_id`` 写入，重复收藏按幂等处理。"""

    book_id = serializers.PrimaryKeyRelatedField(
        queryset=Book.objects.all(),
        source="book",
        write_only=True,
        help_text="收藏的图书 ID",
    )
    book = BookBriefSerializer(read_only=True)

    class Meta:
        model = Favorite
        fields = ("id", "book", "book_id", "created_at")
        read_only_fields = ("id", "created_at")

    def create(self, validated_data: dict[str, Any]) -> Favorite:
        favorite, _ = Favorite.objects.get_or_create(
            user=self.context["request"].user,
            book=validated_data["book"],
        )
        return favorite
