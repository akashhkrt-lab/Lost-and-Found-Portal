
import os
import uuid

import cloudinary
import cloudinary.uploader
import cloudinary.utils

from PIL import Image
from werkzeug.utils import secure_filename

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")
MAX_CONTENT_LENGTH = 5 * 1024 * 1024

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

ALLOWED_FORMATS = {
    "png": "PNG",
    "jpg": "JPEG",
    "jpeg": "JPEG",
    "webp": "WEBP",
}


def configure_cloudinary():
    cloudinary.config(
        cloud_name=os.environ.get("CLOUDINARY_CLOUD_NAME"),
        api_key=os.environ.get("CLOUDINARY_API_KEY"),
        api_secret=os.environ.get("CLOUDINARY_API_SECRET"),
        secure=True
    )


def save_image(file, upload_folder=None):
    if not file or not file.filename:
        return None

    if "." not in file.filename:
        raise ValueError("Invalid image format")

    extension = file.filename.rsplit(".", 1)[1].lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError("Invalid image format")

    try:
        image = Image.open(file)

        if image.format != ALLOWED_FORMATS[extension]:
            raise ValueError("Invalid image format")

        image.verify()
        file.seek(0)

    except Exception:
        raise ValueError("Invalid image file")

    configure_cloudinary()

    if not all([
        os.environ.get("CLOUDINARY_CLOUD_NAME"),
        os.environ.get("CLOUDINARY_API_KEY"),
        os.environ.get("CLOUDINARY_API_SECRET")
    ]):
        raise RuntimeError("Cloudinary credentials are not configured.")

    safe_name = secure_filename(file.filename)
    public_id = f"lost_found/{uuid.uuid4().hex}_{safe_name.rsplit('.', 1)[0]}"

    result = cloudinary.uploader.upload(
        file,
        public_id=public_id,
        resource_type="image"
    )

    return result["public_id"]


def get_image_url(public_id):
    if not public_id:
        return None

    configure_cloudinary()

    return cloudinary.utils.cloudinary_url(
        public_id,
        secure=True
    )[0]


def delete_image(public_id):
    if not public_id:
        return

    configure_cloudinary()

    cloudinary.uploader.destroy(
        public_id,
        resource_type="image"
    )
