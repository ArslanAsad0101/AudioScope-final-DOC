import 'dart:io';
import 'dart:ui';
import 'dart:async';
import 'package:flutter/material.dart';
import 'package:http/http.dart' as http;
import 'package:file_picker/file_picker.dart';
import 'package:audioplayers/audioplayers.dart';
import 'package:path_provider/path_provider.dart';
import 'package:loading_animation_widget/loading_animation_widget.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:record/record.dart';
import 'package:permission_handler/permission_handler.dart';
import 'dart:convert';
import 'auth_service.dart';
import 'auth_screens.dart';
import 'mixer_screen.dart';

// --- Configuration ---
const String DEFAULT_IP = 'http://127.0.0.1:8000'; 
String apiBaseUrl = DEFAULT_IP;
late SharedPreferences prefs;

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  prefs = await SharedPreferences.getInstance();
  apiBaseUrl = prefs.getString('api_ip') ?? DEFAULT_IP;
  
  // Check for login token
  bool isLoggedIn = false;
  try {
    final authService = AuthService();
    final token = await authService.getToken();
    isLoggedIn = token != null;
  } catch (e) {
    print('Error checking token (likely Libsecret issue in WSL): $e');
    isLoggedIn = false;
  }

  runApp(AudioScopeApp(isLoggedIn: isLoggedIn));
}

class AudioScopeApp extends StatelessWidget {
  final bool isLoggedIn;
  const AudioScopeApp({Key? key, required this.isLoggedIn}) : super(key: key);

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'AudioScope',
      debugShowCheckedModeBanner: false,
      theme: ThemeData.dark().copyWith(
        scaffoldBackgroundColor: const Color(0xFF0F0F1E),
        primaryColor: const Color(0xFF6C63FF),
        colorScheme: const ColorScheme.dark(
          primary: Color(0xFF6C63FF),
          secondary: Color(0xFF00D2FF),
          surface: Color(0xFF1A1A2E),
          background: Color(0xFF0F0F1E),
        ),
        textTheme: const TextTheme(
          headlineSmall: TextStyle(fontWeight: FontWeight.bold, color: Colors.white, fontFamily: 'Roboto'),
          titleLarge: TextStyle(fontWeight: FontWeight.bold, color: Colors.white, fontSize: 26, letterSpacing: 1.1),
          bodyMedium: TextStyle(color: Colors.white70, fontSize: 16),
        ),
        elevatedButtonTheme: ElevatedButtonThemeData(
          style: ElevatedButton.styleFrom(
            backgroundColor: const Color(0xFF6C63FF),
            foregroundColor: Colors.white,
            padding: const EdgeInsets.symmetric(vertical: 18, horizontal: 32),
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(30)),
            elevation: 8,
            shadowColor: const Color(0xFF6C63FF).withOpacity(0.5),
          ),
        ),
      ),
      home: isLoggedIn ? const HomeScreen() : const LoginScreen(),
    );
  }
}

// --- Reusable Background Widget ---
class PremiumBackground extends StatelessWidget {
  final Widget child;
  const PremiumBackground({Key? key, required this.child}) : super(key: key);

  @override
  Widget build(BuildContext context) {
    return Stack(
      children: [
        Container(
          decoration: const BoxDecoration(
            gradient: LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [Color(0xFF0F0F1E), Color(0xFF1A1A2E), Color(0xFF16213E)],
            ),
          ),
        ),
        Positioned(
          top: -100, right: -100,
          child: Container(
            width: 300, height: 300,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: const Color(0xFF6C63FF).withOpacity(0.1),
              boxShadow: [BoxShadow(color: const Color(0xFF6C63FF).withOpacity(0.2), blurRadius: 100)],
            ),
          ),
        ),
        Positioned(
          bottom: -50, left: -50,
          child: Container(
            width: 200, height: 200,
            decoration: BoxDecoration(
              shape: BoxShape.circle,
              color: const Color(0xFF00D2FF).withOpacity(0.1),
              boxShadow: [BoxShadow(color: const Color(0xFF00D2FF).withOpacity(0.2), blurRadius: 100)],
            ),
          ),
        ),
        SafeArea(child: child),
      ],
    );
  }
}

// --- Home Screen ---
class HomeScreen extends StatelessWidget {
  const HomeScreen({Key? key}) : super(key: key);

  void _navigateTo(BuildContext context, Widget screen) {
    Navigator.push(context, MaterialPageRoute(builder: (context) => screen));
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      extendBodyBehindAppBar: true,
      appBar: AppBar(
        backgroundColor: Colors.transparent,
        elevation: 0,
        title: const Text('AudioScope', style: TextStyle(fontWeight: FontWeight.w900)),
        actions: [
          IconButton(
            icon: const Icon(Icons.settings_outlined),
            onPressed: () => _navigateTo(context, const SettingsScreen()),
          ),
        ],
      ),
      body: PremiumBackground(
        child: Padding(
          padding: const EdgeInsets.all(24.0),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              const Spacer(),
              Center(
                child: Container(
                  padding: const EdgeInsets.all(30),
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    gradient: const LinearGradient(
                      colors: [Color(0xFF6C63FF), Color(0xFF00D2FF)],
                      begin: Alignment.topLeft,
                      end: Alignment.bottomRight,
                    ),
                    boxShadow: [
                      BoxShadow(color: const Color(0xFF6C63FF).withOpacity(0.4), blurRadius: 30, offset: const Offset(0, 10)),
                    ],
                  ),
                  child: const Icon(Icons.graphic_eq, size: 80, color: Colors.white),
                ),
              ),
              const SizedBox(height: 40),
              Text('Crystal Clear Audio', style: Theme.of(context).textTheme.titleLarge, textAlign: TextAlign.center),
              const SizedBox(height: 12),
              Text('Enhance your recordings with state-of-the-art AI noise reduction.', style: Theme.of(context).textTheme.bodyMedium, textAlign: TextAlign.center),
              const Spacer(),
              
              // NEW: Live Mode Button
              _HomeButton(
                icon: Icons.mic_external_on,
                label: 'Live Mode (Beta)',
                color: Colors.redAccent,
                onPressed: () => _navigateTo(context, const LiveModeScreen()),
              ),
              const SizedBox(height: 16),
              _HomeButton(
                icon: Icons.mic_rounded,
                label: 'Record Voice Note',
                color: const Color(0xFF00D2FF),
                onPressed: () => _navigateTo(context, const RecordScreen()),
              ),
              const SizedBox(height: 16),
              _HomeButton(
                icon: Icons.upload_file_rounded,
                label: 'Upload & Enhance',
                color: const Color(0xFF6C63FF),
                onPressed: () => _navigateTo(context, const UploadScreen()),
              ),
              const SizedBox(height: 16),
              _HomeButton(
                icon: Icons.history_rounded,
                label: 'My Library',
                color: const Color(0xFF1A1A2E),
                isSecondary: true,
                onPressed: () => _navigateTo(context, const HistoryScreen()),
              ),
              const SizedBox(height: 40),
            ],
          ),
        ),
      ),
    );
  }
}

class _HomeButton extends StatelessWidget {
  final IconData icon;
  final String label;
  final Color color;
  final VoidCallback onPressed;
  final bool isSecondary;

  const _HomeButton({Key? key, required this.icon, required this.label, required this.color, required this.onPressed, this.isSecondary = false}) : super(key: key);

  @override
  Widget build(BuildContext context) {
    return ElevatedButton(
      onPressed: onPressed,
      style: ElevatedButton.styleFrom(
        backgroundColor: isSecondary ? Colors.transparent : color,
        foregroundColor: Colors.white,
        elevation: isSecondary ? 0 : 8,
        side: isSecondary ? const BorderSide(color: Colors.white24, width: 1.5) : null,
        padding: const EdgeInsets.symmetric(vertical: 20),
      ),
      child: Row(
        mainAxisAlignment: MainAxisAlignment.center,
        children: [
          Icon(icon),
          const SizedBox(width: 12),
          Text(label, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold)),
        ],
      ),
    );
  }
}

// --- NEW: Live Mode Screen ---
class LiveModeScreen extends StatefulWidget {
  const LiveModeScreen({Key? key}) : super(key: key);

  @override
  _LiveModeScreenState createState() => _LiveModeScreenState();
}

class _LiveModeScreenState extends State<LiveModeScreen> {
  bool _isLive = false;
  String _status = "Tap Start to begin Live Processing";

  void _toggleLive() {
    setState(() {
      _isLive = !_isLive;
      if (_isLive) {
        _status = "Listening... (Simulated)";
        // In a real implementation, this would stream audio.
        // For now, we show the UI state.
      } else {
        _status = "Stopped.";
      }
    });
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Live Mode (Beta)'), backgroundColor: Colors.transparent, elevation: 0),
      extendBodyBehindAppBar: true,
      body: PremiumBackground(
        child: Center(
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Container(
                width: 250,
                height: 250,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  border: Border.all(color: _isLive ? Colors.redAccent : Colors.white24, width: 4),
                  boxShadow: _isLive ? [BoxShadow(color: Colors.redAccent.withOpacity(0.4), blurRadius: 50, spreadRadius: 10)] : [],
                ),
                child: Center(
                  child: Icon(
                    Icons.mic,
                    size: 100,
                    color: _isLive ? Colors.redAccent : Colors.white54,
                  ),
                ),
              ),
              const SizedBox(height: 40),
              Text(
                _status,
                style: const TextStyle(fontSize: 20, color: Colors.white70),
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: 60),
              ElevatedButton.icon(
                onPressed: _toggleLive,
                icon: Icon(_isLive ? Icons.stop : Icons.play_arrow),
                label: Text(_isLive ? 'Stop Live Mode' : 'Start Live Mode'),
                style: ElevatedButton.styleFrom(
                  backgroundColor: _isLive ? Colors.red : Colors.green,
                  padding: const EdgeInsets.symmetric(horizontal: 40, vertical: 20),
                ),
              ),
              const SizedBox(height: 20),
              const Padding(
                padding: EdgeInsets.symmetric(horizontal: 40),
                child: Text(
                  "Note: True real-time processing requires low-latency streaming which is limited by network speed. This is a simulation of the UI flow.",
                  textAlign: TextAlign.center,
                  style: TextStyle(color: Colors.white30, fontSize: 12),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}

// --- Record Screen ---
class RecordScreen extends StatefulWidget {
  const RecordScreen({Key? key}) : super(key: key);

  @override
  _RecordScreenState createState() => _RecordScreenState();
}

class _RecordScreenState extends State<RecordScreen> {
  late AudioRecorder _audioRecorder;
  bool _isRecording = false;
  String? _recordedPath;
  Timer? _timer;
  int _recordDuration = 0;

  @override
  void initState() {
    super.initState();
    _audioRecorder = AudioRecorder();
  }

  @override
  void dispose() {
    _audioRecorder.dispose();
    _timer?.cancel();
    super.dispose();
  }

  Future<void> _startRecording() async {
    try {
      if (await _audioRecorder.hasPermission()) {
        final dir = await getApplicationDocumentsDirectory();
        final path = '${dir.path}/recording_${DateTime.now().millisecondsSinceEpoch}.m4a';
        
        await _audioRecorder.start(const RecordConfig(), path: path);
        
        setState(() {
          _isRecording = true;
          _recordedPath = null;
          _recordDuration = 0;
        });

        _timer = Timer.periodic(const Duration(seconds: 1), (timer) {
          setState(() {
            _recordDuration++;
          });
        });
      }
    } catch (e) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Error starting record: $e')));
    }
  }

  Future<void> _stopRecording() async {
    try {
      final path = await _audioRecorder.stop();
      _timer?.cancel();
      
      setState(() {
        _isRecording = false;
        _recordedPath = path;
      });
    } catch (e) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Error stopping record: $e')));
    }
  }

  Future<void> _uploadAndEnhance() async {
    if (_recordedPath == null) return;
    Navigator.pushReplacement(
      context,
      MaterialPageRoute(builder: (context) => UploadScreen(initialFilePath: _recordedPath)),
    );
  }

  String _formatDuration(int seconds) {
    final minutes = (seconds / 60).floor();
    final remainingSeconds = seconds % 60;
    return '${minutes.toString().padLeft(2, '0')}:${remainingSeconds.toString().padLeft(2, '0')}';
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Record Audio'), backgroundColor: Colors.transparent, elevation: 0),
      extendBodyBehindAppBar: true,
      body: PremiumBackground(
        child: Center(
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Text(
                _isRecording ? 'Recording...' : 'Tap to Record',
                style: const TextStyle(fontSize: 24, fontWeight: FontWeight.bold, color: Colors.white),
              ),
              const SizedBox(height: 20),
              Text(
                _formatDuration(_recordDuration),
                style: const TextStyle(fontSize: 48, fontWeight: FontWeight.w300, color: Colors.white),
              ),
              const SizedBox(height: 60),
              GestureDetector(
                onTap: _isRecording ? _stopRecording : _startRecording,
                child: Container(
                  width: 100,
                  height: 100,
                  decoration: BoxDecoration(
                    shape: BoxShape.circle,
                    color: _isRecording ? Colors.red : Theme.of(context).primaryColor,
                    boxShadow: [
                      BoxShadow(
                        color: (_isRecording ? Colors.red : Theme.of(context).primaryColor).withOpacity(0.5),
                        blurRadius: 30,
                        spreadRadius: 5,
                      )
                    ],
                  ),
                  child: Icon(
                    _isRecording ? Icons.stop : Icons.mic,
                    size: 50,
                    color: Colors.white,
                  ),
                ),
              ),
              const SizedBox(height: 40),
              if (_recordedPath != null && !_isRecording)
                ElevatedButton.icon(
                  onPressed: _uploadAndEnhance,
                  icon: const Icon(Icons.auto_awesome),
                  label: const Text('Enhance Recording'),
                  style: ElevatedButton.styleFrom(
                    backgroundColor: Theme.of(context).colorScheme.secondary,
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }
}

// --- Upload Screen (Modified to accept initial file) ---
class UploadScreen extends StatefulWidget {
  final String? initialFilePath;
  const UploadScreen({Key? key, this.initialFilePath}) : super(key: key);

  @override
  _UploadScreenState createState() => _UploadScreenState();
}

class _UploadScreenState extends State<UploadScreen> {
  String _status = 'Ready to enhance';
  bool _isLoading = false;
  String? _filePath;
  String? _fileName;

  @override
  void initState() {
    super.initState();
    if (widget.initialFilePath != null) {
      _filePath = widget.initialFilePath;
      _fileName = widget.initialFilePath!.split('/').last;
      WidgetsBinding.instance.addPostFrameCallback((_) => _startUploadProcess());
    }
  }

  Future<void> _pickFile() async {
    FilePickerResult? result = await FilePicker.platform.pickFiles(
      type: FileType.audio,
      allowedExtensions: ['mp3', 'wav', 'm4a'],
    );

    if (result != null) {
      setState(() {
        _filePath = result.files.first.path;
        _fileName = result.files.first.name;
      });
      _startUploadProcess();
    }
  }

  Future<void> _startUploadProcess() async {
    if (_filePath == null) return;

    setState(() {
      _isLoading = true;
      _status = 'Uploading $_fileName...';
    });

    try {
      final token = await AuthService().getToken();
      if (token == null) throw Exception('Not logged in');

      var request = http.MultipartRequest('POST', Uri.parse('$apiBaseUrl/upload'));
      request.headers['Authorization'] = 'Bearer $token';
      request.files.add(await http.MultipartFile.fromPath('file', _filePath!, filename: _fileName));

      var response = await request.send();
      if (response.statusCode != 200) throw Exception('Upload failed: ${response.statusCode}');

      var uploadResponseData = await response.stream.bytesToString();
      var uploadJson = jsonDecode(uploadResponseData);
      String serverFilename = uploadJson['filename'];

      setState(() {
        _status = 'Enhancing... This uses AI, please wait.';
      });

      var enhanceResponse = await http.post(
        Uri.parse('$apiBaseUrl/enhance/$serverFilename'),
        headers: {'Authorization': 'Bearer $token'},
      );
      if (enhanceResponse.statusCode != 200) {
        var errorJson = jsonDecode(enhanceResponse.body);
        throw Exception(errorJson['detail']);
      }

      setState(() {
        _isLoading = false;
        _status = 'Done!';
      });

      Navigator.pushReplacement(context, MaterialPageRoute(builder: (context) => const HistoryScreen()));

    } catch (e) {
      setState(() {
        _isLoading = false;
        _status = 'Error: $e';
      });
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Error: $e'), backgroundColor: Colors.redAccent));
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Enhance Audio'), backgroundColor: Colors.transparent, elevation: 0),
      extendBodyBehindAppBar: true,
      body: PremiumBackground(
        child: Padding(
          padding: const EdgeInsets.all(24.0),
          child: Column(
            mainAxisAlignment: MainAxisAlignment.center,
            children: [
              Container(
                width: 200,
                height: 200,
                decoration: BoxDecoration(
                  shape: BoxShape.circle,
                  color: Colors.white.withOpacity(0.05),
                  border: Border.all(color: Colors.white10),
                ),
                child: Center(
                  child: _isLoading
                      ? LoadingAnimationWidget.staggeredDotsWave(color: Theme.of(context).primaryColor, size: 80)
                      : Icon(Icons.cloud_upload_outlined, size: 80, color: Theme.of(context).primaryColor),
                ),
              ),
              const SizedBox(height: 40),
              Text(
                _status,
                style: const TextStyle(fontSize: 18, color: Colors.white70),
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: 40),
              if (!_isLoading)
                SizedBox(
                  width: double.infinity,
                  child: ElevatedButton.icon(
                    icon: const Icon(Icons.folder_open),
                    label: const Text('Select File from Storage'),
                    onPressed: _pickFile,
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }
}

// --- History Screen ---
class HistoryScreen extends StatefulWidget {
  const HistoryScreen({Key? key}) : super(key: key);

  @override
  _HistoryScreenState createState() => _HistoryScreenState();
}

class _HistoryScreenState extends State<HistoryScreen> {
  List<dynamic> _historyFiles = [];
  bool _isLoading = true;
  final AudioPlayer _audioPlayer = AudioPlayer();
  String? _playingFile;

  @override
  void initState() {
    super.initState();
    _fetchHistory();
  }

  @override
  void dispose() {
    _audioPlayer.dispose();
    super.dispose();
  }

  Future<void> _fetchHistory() async {
    setState(() { _isLoading = true; });
    try {
      final token = await AuthService().getToken();
      if (token == null) return;

      final response = await http.get(
        Uri.parse('$apiBaseUrl/history'),
        headers: {'Authorization': 'Bearer $token'},
      );
      if (response.statusCode == 200) {
        setState(() {
          _historyFiles = jsonDecode(response.body);
        });
      }
    } catch (e) {
      print('Error loading history: $e');
    }
    setState(() { _isLoading = false; });
  }

  Future<void> _playAudio(String filename, String type) async {
    // type is 'original' or 'enhanced'
    final dir = await getApplicationDocumentsDirectory();
    final localFilename = '${type}_$filename';
    final localPath = '${dir.path}/$localFilename';
    
    if (_playingFile == localFilename) {
      await _audioPlayer.stop();
      setState(() { _playingFile = null; });
      return;
    }

    try {
      File f = File(localPath);
      if (!await f.exists()) {
        final endpoint = type == 'enhanced' ? 'static' : 'uploads';
        final url = '$apiBaseUrl/$endpoint/$filename';
        
        final response = await http.get(Uri.parse(url));
        if (response.statusCode == 200) {
          await f.writeAsBytes(response.bodyBytes);
        } else {
          throw Exception('Download failed');
        }
      }

      await _audioPlayer.play(DeviceFileSource(localPath));
      setState(() { _playingFile = localFilename; });

      _audioPlayer.onPlayerStateChanged.listen((state) {
        if (state == PlayerState.completed || state == PlayerState.stopped) {
          setState(() { _playingFile = null; });
        }
      });
    } catch (e) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('Error: $e')));
    }
  }

  void _openMixer(Map<String, dynamic> fileData) {
    if (fileData['tracks'] == null || fileData['tracks']['tracks'] == null) return;
    
    final tracks = fileData['tracks']['tracks'];
    Navigator.push(
      context, 
      MaterialPageRoute(
        builder: (_) => MixerScreen(
          speechUrl: '$apiBaseUrl/static/${tracks['speech']}',
          ambiguousUrl: '$apiBaseUrl/static/${tracks['ambiguous']}',
          noiseUrl: '$apiBaseUrl/static/${tracks['noise']}',
          filename: fileData['filename'] ?? 'mix',
          contextLabel: tracks['context'] ?? "Ambience", // Pass Context to Mixer
        )
      )
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('My Library'), backgroundColor: Colors.transparent, elevation: 0),
      extendBodyBehindAppBar: true,
      body: PremiumBackground(
        child: _isLoading
            ? Center(child: LoadingAnimationWidget.staggeredDotsWave(color: Theme.of(context).primaryColor, size: 60))
            : _historyFiles.isEmpty
                ? const Center(child: Text('No enhanced files yet.', style: TextStyle(color: Colors.white54)))
                : ListView.builder(
                    padding: const EdgeInsets.all(16),
                    itemCount: _historyFiles.length,
                    itemBuilder: (context, index) {
                      final file = _historyFiles[index];
                      final hasTracks = file['tracks'] != null;
                      final displayFilename = file['original_filename'] ?? 'Unknown Audio';
                      final sizeMB = (file['size_bytes'] ?? 0) / 1024 / 1024;

                      return Container(
                        margin: const EdgeInsets.only(bottom: 12),
                        decoration: BoxDecoration(
                          color: Colors.white.withOpacity(0.05),
                          borderRadius: BorderRadius.circular(16),
                          border: Border.all(color: Colors.white10),
                        ),
                        child: Column(
                          children: [
                            ListTile(
                              contentPadding: const EdgeInsets.symmetric(horizontal: 20, vertical: 8),
                              title: Text(
                                displayFilename,
                                style: const TextStyle(fontWeight: FontWeight.bold, color: Colors.white),
                                overflow: TextOverflow.ellipsis,
                              ),
                              subtitle: Text(
                                'Size: ${sizeMB.toStringAsFixed(1)} MB',
                                style: const TextStyle(color: Colors.white54, fontSize: 12),
                              ),
                            ),
                            Padding(
                              padding: const EdgeInsets.symmetric(horizontal: 16.0, vertical: 8.0),
                              child: Row(
                                mainAxisAlignment: MainAxisAlignment.spaceEvenly,
                                children: [
                                  if (!hasTracks && file['storage_filename'] != null)
                                    ElevatedButton.icon(
                                      icon: const Icon(Icons.play_arrow),
                                      label: const Text('Original'),
                                      style: ElevatedButton.styleFrom(backgroundColor: Colors.white10),
                                      onPressed: () => _playAudio(file['storage_filename'], 'original'),
                                    ),

                                  if (hasTracks)
                                    ElevatedButton.icon(
                                      icon: const Icon(Icons.tune),
                                      label: const Text('Open Mixer 🎛️'),
                                      style: ElevatedButton.styleFrom(backgroundColor: Colors.orange),
                                      onPressed: () => _openMixer(file),
                                    )
                                  else if (file['filename'] != null)
                                    ElevatedButton.icon(
                                      icon: const Icon(Icons.auto_awesome),
                                      label: const Text('Play Enhanced'),
                                      style: ElevatedButton.styleFrom(backgroundColor: Theme.of(context).primaryColor),
                                      onPressed: () => _playAudio(file['filename'], 'enhanced'),
                                    ),
                                ],
                              ),
                            ),
                          ],
                        ),
                      );
                    },
                  ),
      ),
    );
  }
}

// Settings Screen Placeholder
class SettingsScreen extends StatelessWidget {
  const SettingsScreen({Key? key}) : super(key: key);

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text("Settings"), backgroundColor: Colors.transparent),
      backgroundColor: const Color(0xFF0F0F1E),
      body: Center(
        child: Column(
          mainAxisAlignment: MainAxisAlignment.center,
          children: [
            const Icon(Icons.settings, size: 80, color: Colors.white24),
            const SizedBox(height: 20),
            const Text("Settings Coming Soon", style: TextStyle(color: Colors.white54)),
            const SizedBox(height: 40),
            ElevatedButton(
              onPressed: () async {
                 await AuthService().logout();
                 Navigator.pushAndRemoveUntil(
                   context, 
                   MaterialPageRoute(builder: (context) => const LoginScreen()),
                   (route) => false
                 );
              },
              style: ElevatedButton.styleFrom(backgroundColor: Colors.red),
              child: const Text("Logout"),
            )
          ],
        ),
      ),
    );
  }
}
