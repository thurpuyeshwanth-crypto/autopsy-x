def find_user(users, email):
    for user in users:
        if user["email"] == email:
            return user


def display_name(users, email):
    return find_user(users, email).get("name").title()
