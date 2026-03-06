from fastapi import FastAPI, File, UploadFile, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import tensorflow as tf
import numpy as np
from PIL import Image
import io
import os

app = FastAPI(
    title="Content Safety Detection API",
    description="Detects NSFW and violent content in images",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Configuration ---
MODEL_PATH = os.getenv("MODEL_PATH", "models/best_model.h5")
CLASS_NAMES = ['drawings', 'hentai', 'neutral', 'porn', 'sexy']
IMG_SIZE = 224

# Load model at startup
print(f"Loading model from: {MODEL_PATH}")
model = tf.keras.models.load_model(MODEL_PATH, compile=False)
print("✅ Model loaded successfully!")


def preprocess_image(image_bytes: bytes) -> np.ndarray:
    """Load and preprocess an image for the model."""
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    img = img.resize((IMG_SIZE, IMG_SIZE))
    img_array = np.array(img, dtype=np.float32) / 255.0
    return np.expand_dims(img_array, axis=0)


def get_safety_status(predicted_class: str, confidence: float) -> dict:
    """Determine safety status based on prediction."""
    if predicted_class == "neutral" and confidence > 0.6:
        return {"status": "SAFE", "action": "allow", "message": "Content is appropriate"}
    elif predicted_class in ["porn", "hentai"] and confidence > 0.3:
        return {"status": "BLOCKED", "action": "block", "message": "Explicit content detected"}
    elif predicted_class == "sexy" and confidence > 0.4:
        return {"status": "WARNING", "action": "flag", "message": "Potentially inappropriate content"}
    elif predicted_class == "drawings" and confidence > 0.5:
        return {"status": "REVIEW", "action": "review", "message": "Animated content – review recommended"}
    else:
        return {"status": "REVIEW", "action": "review", "message": "Uncertain classification – manual review needed"}


@app.get("/")
def root():
    return {"message": "Content Safety Detection API is running", "version": "1.0.0"}


@app.get("/health")
def health_check():
    return {"status": "healthy", "model_loaded": model is not None}


@app.post("/predict")
async def predict(file: UploadFile = File(...)):
    """
    Upload an image and get a content safety prediction.
    
    Returns:
    - predicted_class: The detected content category
    - confidence: Confidence score (0-1)
    - safety: Safety assessment (SAFE / WARNING / BLOCKED / REVIEW)
    - all_scores: Scores for all classes
    """
    # Validate file type
    if not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="File must be an image (jpg, png, etc.)")

    try:
        image_bytes = await file.read()
        img_array = preprocess_image(image_bytes)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Could not process image: {str(e)}")

    # Run inference
    predictions = model(img_array, training=False).numpy()[0]
    predicted_idx = int(np.argmax(predictions))
    predicted_class = CLASS_NAMES[predicted_idx]
    confidence = float(predictions[predicted_idx])

    # Build response
    all_scores = {cls: round(float(score), 4) for cls, score in zip(CLASS_NAMES, predictions)}
    safety = get_safety_status(predicted_class, confidence)

    return {
        "filename": file.filename,
        "predicted_class": predicted_class,
        "confidence": round(confidence, 4),
        "safety": safety,
        "all_scores": all_scores
    }


@app.post("/predict/batch")
async def predict_batch(files: list[UploadFile] = File(...)):
    """Upload multiple images and get predictions for all of them."""
    if len(files) > 10:
        raise HTTPException(status_code=400, detail="Maximum 10 images per batch request")

    results = []
    for file in files:
        if not file.content_type.startswith("image/"):
            results.append({"filename": file.filename, "error": "Not a valid image"})
            continue
        try:
            image_bytes = await file.read()
            img_array = preprocess_image(image_bytes)
            predictions = model(img_array, training=False).numpy()[0]
            predicted_idx = int(np.argmax(predictions))
            predicted_class = CLASS_NAMES[predicted_idx]
            confidence = float(predictions[predicted_idx])
            safety = get_safety_status(predicted_class, confidence)
            results.append({
                "filename": file.filename,
                "predicted_class": predicted_class,
                "confidence": round(confidence, 4),
                "safety": safety,
            })
        except Exception as e:
            results.append({"filename": file.filename, "error": str(e)})

    safe_count = sum(1 for r in results if r.get("safety", {}).get("status") == "SAFE")
    unsafe_count = len(results) - safe_count

    return {
        "total": len(results),
        "safe_count": safe_count,
        "unsafe_count": unsafe_count,
        "results": results
    }
