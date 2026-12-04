// Prepares a photo on the phone before upload (A2 §7.4: catch bad files
// before any backend call). Large phone photos are shrunk, which also makes
// reading faster and cheaper (NFR-08).

export const MAX_UPLOAD_BYTES = 3_500_000
const MAX_SIDE = 1600

export class PhotoError extends Error {}

export async function preparePhoto(file) {
  if (!file || !file.type.startsWith('image/')) {
    throw new PhotoError("That file isn't a photo. Please choose a picture of the menu.")
  }
  if (file.size === 0) {
    throw new PhotoError('That photo is empty. Please take it again.')
  }

  try {
    const bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' })
    const scale = Math.min(1, MAX_SIDE / Math.max(bitmap.width, bitmap.height))
    const canvas = document.createElement('canvas')
    canvas.width = Math.round(bitmap.width * scale)
    canvas.height = Math.round(bitmap.height * scale)
    canvas.getContext('2d').drawImage(bitmap, 0, 0, canvas.width, canvas.height)
    bitmap.close?.()
    const blob = await new Promise((resolve) => canvas.toBlob(resolve, 'image/jpeg', 0.85))
    if (blob && blob.size > 0) return blob
  } catch {
    // Browser couldn't decode or resize it: fall through and try the original.
  }

  if (file.size > MAX_UPLOAD_BYTES) {
    throw new PhotoError('That photo is too large. Please try a closer or smaller photo.')
  }
  return file
}
