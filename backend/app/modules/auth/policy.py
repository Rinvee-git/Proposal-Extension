OWNER_EMAIL = "rbetonio@southernleytestateu.edu.ph"


def is_owner(email: str) -> bool:
    return email.strip().lower() == OWNER_EMAIL
