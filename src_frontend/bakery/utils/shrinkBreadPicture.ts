// Bread pictures are shown at most a few hundred pixels wide (cards, mails),
// so 800 pixels stay sharp on high-density screens.
const MAX_EDGE_IN_PIXELS = 800;

// The reverse proxy refuses uploads above 1 MB.
const MAX_FILE_SIZE_IN_BYTES = 900 * 1024;

const JPEG_QUALITIES_TO_TRY = [0.8, 0.6, 0.4];

/**
 * Scales the picture down and re-encodes it as JPEG before the upload.
 * Falls back to the original file if the browser can't decode it (e.g. HEIC
 * on desktop browsers) or the result is still too big: the server then
 * answers as it would without shrinking.
 */
export async function shrinkBreadPicture(original: File): Promise<File> {
  try {
    const image = await loadImage(original);
    const canvas = drawScaledDown(image);

    for (const quality of JPEG_QUALITIES_TO_TRY) {
      const jpeg = await exportAsJpeg(canvas, quality);
      if (jpeg.size <= MAX_FILE_SIZE_IN_BYTES) {
        return new File([jpeg], withJpegExtension(original.name), {
          type: "image/jpeg",
        });
      }
    }
    return original;
  } catch {
    return original;
  }
}

async function loadImage(file: File): Promise<HTMLImageElement> {
  const url = URL.createObjectURL(file);
  try {
    const image = new Image();
    image.src = url;
    await image.decode();
    return image;
  } finally {
    URL.revokeObjectURL(url);
  }
}

function drawScaledDown(image: HTMLImageElement): HTMLCanvasElement {
  // naturalWidth and naturalHeight already follow the EXIF orientation.
  const longestEdge = Math.max(image.naturalWidth, image.naturalHeight);
  const scale = Math.min(1, MAX_EDGE_IN_PIXELS / longestEdge);

  const canvas = document.createElement("canvas");
  canvas.width = Math.round(image.naturalWidth * scale);
  canvas.height = Math.round(image.naturalHeight * scale);

  const context = canvas.getContext("2d");
  if (context === null) {
    throw new Error("Canvas 2D context is not available");
  }
  // JPEG has no transparency: transparent areas would turn black otherwise.
  context.fillStyle = "white";
  context.fillRect(0, 0, canvas.width, canvas.height);
  context.imageSmoothingEnabled = true;
  context.imageSmoothingQuality = "high";
  context.drawImage(image, 0, 0, canvas.width, canvas.height);
  return canvas;
}

function exportAsJpeg(
  canvas: HTMLCanvasElement,
  quality: number,
): Promise<Blob> {
  return new Promise((resolve, reject) => {
    canvas.toBlob(
      (blob) => {
        if (blob === null) {
          reject(new Error("The picture could not be encoded as JPEG"));
        } else {
          resolve(blob);
        }
      },
      "image/jpeg",
      quality,
    );
  });
}

function withJpegExtension(fileName: string): string {
  const nameWithoutExtension = fileName.replace(/\.[^.]*$/, "");
  return `${nameWithoutExtension}.jpg`;
}
