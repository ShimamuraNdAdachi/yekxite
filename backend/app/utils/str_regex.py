import re
from app.constant.value.pattern import USER_NAME_PATTERN, EMAIL_PATTERN


# def truncate_content(content: str | None, max_length: int = 100) -> str | None:
#     """
#     截断文章内容，超过指定长度则保留前max_length个字符
#     :param content: 原始文章内容
#     :param max_length: 最大保留长度（默认100）,若为-1（包括小于0）则不做处理
#     :return: 处理后的内容
#     """
#     # 处理空值情况
#     if content is None:
#         return None
#
#     # 长度不足则直接返回,若设置-1则不做处理
#     if len(content) <= max_length or max_length < 0:
#         return content
#     # 超过长度则截断
#     return content[:max_length]


def check_user_unique_identifier(input_str: str) -> str | None:
    """
    判断输入字符串是符合规则的用户名、邮箱，还是无效格式

    参数:
        input_str: 待校验的字符串（用户名/邮箱）

    返回:
        str: 'username' - 符合用户名规则
             'email'    - 符合邮箱规则
             'invalid'  - 无效格式
    """
    # 你指定的用户名正则规则：以字母开头，后跟0-14个字母/数字/下划线，总长度1-15位
    username_pattern = USER_NAME_PATTERN
    # 通用邮箱正则规则（覆盖主流邮箱格式）
    email_pattern = EMAIL_PATTERN

    # 先校验用户名
    if re.fullmatch(username_pattern, input_str):
        return 'user_name'
    # 再校验邮箱
    elif re.fullmatch(email_pattern, input_str):
        return 'email'
    # 都不匹配则为无效格式
    else:
        return None


if __name__ == "__main__":
    print(1)
