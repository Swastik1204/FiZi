import { initializeApp } from 'firebase/app'
import { getAuth, GoogleAuthProvider } from 'firebase/auth'
import { getAnalytics } from 'firebase/analytics'
import { 
  getFirestore, 
  enableIndexedDbPersistence,
  connectFirestoreEmulator,
  initializeFirestore,
  CACHE_SIZE_UNLIMITED
} from 'firebase/firestore'

// Your web app's Firebase configuration
const firebaseConfig = {
  apiKey: 'AIzaSyAZmN79iHAdlTVPZuKwM8OS37wprFAhghg',
  authDomain: 'fizi-d1452.firebaseapp.com',
  projectId: 'fizi-d1452',
  storageBucket: 'fizi-d1452.firebasestorage.app',
  messagingSenderId: '79144562610',
  appId: '1:79144562610:web:ee293734e09f92b5137eab',
  measurementId: 'G-HKEZ8FFDN8',
}

// Initialize Firebase
const app = initializeApp(firebaseConfig)

// Initialize Firebase Analytics
export const analytics = getAnalytics(app)

// Initialize Firebase Authentication
export const auth = getAuth(app)

// Initialize Firestore with settings optimized for offline support
export const db = initializeFirestore(app, {
  cacheSizeBytes: CACHE_SIZE_UNLIMITED
})

// Enable offline persistence
enableIndexedDbPersistence(db).catch((err) => {
  if (err.code === 'failed-precondition') {
    // Multiple tabs open, persistence can only be enabled in one tab at a time
    console.warn('Firestore persistence failed: Multiple tabs open')
  } else if (err.code === 'unimplemented') {
    // The current browser doesn't support persistence
    console.warn('Firestore persistence not supported in this browser')
  }
})

// Connect to emulator in development
if (import.meta.env.DEV && import.meta.env.VITE_USE_FIREBASE_EMULATOR === 'true') {
  connectFirestoreEmulator(db, 'localhost', 8080)
}

// Initialize Google Auth Provider
export const googleProvider = new GoogleAuthProvider()

// Configure Google Provider
googleProvider.setCustomParameters({
  prompt: 'select_account',
})

export default app
