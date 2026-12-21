import { API_BASE_URL as ENV_API_BASE_URL } from '@env';

/**
 * Resolved from the mobile/.env file (see .env.example) via react-native-dotenv.
 * Falls back to the local backend dev server so the app runs out of the box.
 */
export const API_BASE_URL = ENV_API_BASE_URL || 'http://10.0.2.2:8000/api/v1';
