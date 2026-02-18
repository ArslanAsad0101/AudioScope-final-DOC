import 'dart:convert';
import 'dart:io';
import 'package:http/http.dart' as http;
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:shared_preferences/shared_preferences.dart';

class AuthService {
  final _storage = const FlutterSecureStorage();

  Future<String> getBaseUrl() async {
    final prefs = await SharedPreferences.getInstance();
    // Default to localhost, configurable via Settings
    return prefs.getString('api_ip') ?? 'http://127.0.0.1:8000';
  }

  // Helper to save token safely
  Future<void> _saveToken(String token) async {
    // 1. Try Secure Storage (Android/iOS only)
    if (!Platform.isLinux) {
      try {
        await _storage.write(key: 'jwt_token', value: token);
      } catch (e) {
        print('Secure storage failed: $e');
      }
    }
    
    // 2. Always save to SharedPreferences as fallback/primary for Linux
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('jwt_token', token);
  }

  Future<String?> login(String email, String password) async {
    final baseUrl = await getBaseUrl();
    try {
      final response = await http.post(
        Uri.parse('$baseUrl/token'),
        body: {
          'username': email,
          'password': password,
        },
      );

      if (response.statusCode == 200) {
        final data = jsonDecode(response.body);
        await _saveToken(data['access_token']);
        return null; // Success
      } else if (response.statusCode == 403) {
          return 'Account not verified. Please check email for OTP.';
      }
      return 'Login failed: ${response.statusCode} - ${response.body}';
    } catch (e) {
      return 'Connection error: $e';
    }
  }

  // UPDATED: Accepts Names
  Future<String?> register(String email, String password, String firstName, String lastName) async {
    final baseUrl = await getBaseUrl();
    try {
      final response = await http.post(
        Uri.parse('$baseUrl/register'),
        headers: {'Content-Type': 'application/json'},
        body: jsonEncode({
          'email': email,
          'password': password,
          'first_name': firstName,
          'last_name': lastName,
        }),
      );

      if (response.statusCode == 200) {
        // Phase 2: Success means "OTP Sent", not "Token Received"
        return null; 
      }
      return 'Signup failed: ${response.body}';
    } catch (e) {
      return 'Connection error: $e';
    }
  }

  // NEW: Verify OTP
  Future<String?> verifyOtp(String email, String otp) async {
    final baseUrl = await getBaseUrl();
    try {
      final response = await http.post(
        Uri.parse('$baseUrl/verify_otp'),
         headers: {'Content-Type': 'application/json'},
        body: jsonEncode({
          'email': email,
          'otp': otp,
        }),
      );

      if (response.statusCode == 200) {
        final data = jsonDecode(response.body);
        await _saveToken(data['access_token']);
        return null; // Success
      }
      return 'Verification failed: ${response.body}';
    } catch (e) {
      return 'Connection error: $e';
    }
  }

  Future<void> logout() async {
    if (!Platform.isLinux) {
      try {
        await _storage.delete(key: 'jwt_token');
      } catch (e) { /* Ignore */ }
    }
    
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove('jwt_token');
  }

  Future<String?> getToken() async {
    if (!Platform.isLinux) {
      try {
        String? token = await _storage.read(key: 'jwt_token');
        if (token != null) return token;
      } catch (e) { /* Ignore */ }
    }
    
    final prefs = await SharedPreferences.getInstance();
    return prefs.getString('jwt_token');
  }
}
