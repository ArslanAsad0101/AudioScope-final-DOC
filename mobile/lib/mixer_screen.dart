import 'dart:io';
import 'dart:async';
import 'package:flutter/material.dart';
import 'package:audioplayers/audioplayers.dart';
import 'package:http/http.dart' as http;
import 'package:path_provider/path_provider.dart';
import 'package:permission_handler/permission_handler.dart';
import 'package:device_info_plus/device_info_plus.dart'; 

class MixerScreen extends StatefulWidget {
  final String speechUrl;
  final String ambiguousUrl;
  final String noiseUrl;
  final String filename; 
  final String contextLabel; // NEW: AI Context Label

  const MixerScreen({
    Key? key,
    required this.speechUrl,
    required this.ambiguousUrl,
    required this.noiseUrl,
    required this.filename,
    this.contextLabel = "Ambience", // Default if not provided
  }) : super(key: key);

  @override
  _MixerScreenState createState() => _MixerScreenState();
}

class _MixerScreenState extends State<MixerScreen> with SingleTickerProviderStateMixin {
  final AudioPlayer _speechPlayer = AudioPlayer();
  final AudioPlayer _ambPlayer = AudioPlayer();
  final AudioPlayer _noisePlayer = AudioPlayer();
  
  double _speechVol = 1.0;
  double _ambVol = 0.5;
  double _noiseVol = 0.0; 

  bool _isLoading = true;
  bool _isPlaying = false;
  Duration _duration = Duration.zero;
  Duration _position = Duration.zero;
  String? _error;
  String _statusMessage = "Initializing...";

  late TabController _tabController;
  Timer? _volDebounce;

  @override
  void initState() {
    super.initState();
    _tabController = TabController(length: 2, vsync: this);
    WidgetsBinding.instance.addPostFrameCallback((_) => _initAudio());
  }
  
  Future<void> _initAudio() async {
    try {
      if (!mounted) return;
      setState(() { _isLoading = true; _error = null; _statusMessage = "Downloading tracks..."; });

      final dir = await getTemporaryDirectory();
      final speechFile = File('${dir.path}/speech_${widget.filename}');
      final ambFile = File('${dir.path}/amb_${widget.filename}');
      final noiseFile = File('${dir.path}/noise_${widget.filename}');

      await Future.wait([
        _download(widget.speechUrl, speechFile),
        _download(widget.ambiguousUrl, ambFile),
        _download(widget.noiseUrl, noiseFile),
      ]);

      if (!mounted) return;
      setState(() => _statusMessage = "Loading Audio Engine...");

      // Sequential Init
      await _speechPlayer.setSourceDeviceFile(speechFile.path);
      await _speechPlayer.setReleaseMode(ReleaseMode.stop);
      
      await _ambPlayer.setSourceDeviceFile(ambFile.path);
      await _ambPlayer.setReleaseMode(ReleaseMode.stop);

      await _noisePlayer.setSourceDeviceFile(noiseFile.path);
      await _noisePlayer.setReleaseMode(ReleaseMode.stop);

      // Initial Volume
      await _updateVolumes();

      _speechPlayer.onDurationChanged.listen((d) { if (mounted) setState(() => _duration = d); });
      _speechPlayer.onPositionChanged.listen((p) { if (mounted) setState(() => _position = p); });
      
      _speechPlayer.onPlayerComplete.listen((_) {
          if (mounted) setState(() { _isPlaying = false; _position = Duration.zero; });
      });

      if (mounted) setState(() => _isLoading = false);

    } catch (e) {
      if (mounted) setState(() { _isLoading = false; _error = "Failed to load audio.\n$e"; });
    }
  }

  Future<void> _download(String url, File file) async {
    if (await file.exists() && await file.length() > 0) return;
    try {
        final response = await http.get(Uri.parse(url)).timeout(const Duration(minutes: 5));
        if (response.statusCode == 200) await file.writeAsBytes(response.bodyBytes);
        else await file.writeAsBytes([]); 
    } catch (e) {
        rethrow;
    }
  }

  Future<void> _updateVolumes() async {
      await Future.wait([
          _speechPlayer.setVolume(_speechVol),
          _ambPlayer.setVolume(_ambVol),
          _noisePlayer.setVolume(_noiseVol),
      ]);
  }

  Future<void> _togglePlay() async {
      if (_isPlaying) {
          await _pauseAll();
      } else {
          await _playAll();
      }
  }

  Future<void> _playAll() async {
    await _updateVolumes();
    await Future.wait([
        _speechPlayer.resume(),
        _ambPlayer.resume(),
        _noisePlayer.resume(),
    ]);
    setState(() => _isPlaying = true);
  }

  Future<void> _pauseAll() async {
    await Future.wait([
        _speechPlayer.pause(),
        _ambPlayer.pause(),
        _noisePlayer.pause(),
    ]);
    setState(() => _isPlaying = false);
  }

  Future<void> _stopAll() async {
    await Future.wait([
        _speechPlayer.stop(),
        _ambPlayer.stop(),
        _noisePlayer.stop(),
    ]);
    setState(() {
         _isPlaying = false;
         _position = Duration.zero; 
     });
  }

  Future<void> _saveToDownloads() async {
    try {
        Directory? downloadDir;

        if (Platform.isAndroid) {
            final androidInfo = await DeviceInfoPlugin().androidInfo;
            if (androidInfo.version.sdkInt >= 30) {
                 var status = await Permission.manageExternalStorage.status;
                 if (!status.isGranted) status = await Permission.manageExternalStorage.request();
            } else {
                 var status = await Permission.storage.request();
                 if (!status.isGranted) throw Exception("Permission denied.");
            }
            downloadDir = Directory('/storage/emulated/0/Download');
        } else {
            downloadDir = await getDownloadsDirectory();
        }

        if (downloadDir == null || !downloadDir.existsSync()) {
            if (Platform.isLinux) {
                downloadDir = Directory('${Platform.environment['HOME']}/Downloads');
            } else {
                downloadDir = await getExternalStorageDirectory(); 
            }
        }
        
        if (downloadDir == null) throw Exception("Could not find Downloads folder");
        if (!downloadDir.existsSync()) downloadDir.createSync(recursive: true);

        final tempDir = await getTemporaryDirectory();
        final speechSource = File('${tempDir.path}/speech_${widget.filename}');
        if (!await speechSource.exists()) throw Exception("Source audio not ready.");

        final targetFile = File('${downloadDir.path}/AudioScope_${widget.filename}');
        await speechSource.copy(targetFile.path);
        
        ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(content: Text("✅ Saved: ${targetFile.path}"), backgroundColor: Colors.green)
        );

    } catch (e) {
        ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(content: Text("Error: $e"), backgroundColor: Colors.red)
        );
    }
  }

  @override
  void dispose() {
    _speechPlayer.dispose();
    _ambPlayer.dispose();
    _noisePlayer.dispose();
    _tabController.dispose();
    _volDebounce?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (_error != null) {
        return Scaffold(
            backgroundColor: Color(0xFF0F0F1E),
            appBar: AppBar(title: Text("Error"), backgroundColor: Colors.transparent),
            body: Center(child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
                Icon(Icons.error, color: Colors.orange),
                SizedBox(height:10), 
                Text(_error!, textAlign: TextAlign.center, style: TextStyle(color: Colors.white)),
                ElevatedButton(onPressed: _initAudio, child: Text("Retry"))
            ]))
        );
    }

    return Scaffold(
      backgroundColor: Color(0xFF0F0F1E),
      appBar: AppBar(
        title: Text("Studio Mixer 🎛️"), 
        backgroundColor: Colors.transparent, elevation: 0,
        actions: [
            IconButton(icon: Icon(Icons.download), onPressed: _saveToDownloads)
        ],
        bottom: TabBar(controller: _tabController, tabs: [ Tab(text:"Mixer", icon: Icon(Icons.tune)), Tab(text:"Ref", icon: Icon(Icons.history)) ])
      ),
      body: _isLoading 
        ? Center(child: CircularProgressIndicator(color: Color(0xFF6C63FF)))
        : Column(
            children: [
               Container(
                   height: 100, 
                   color: Colors.white10, 
                   child: Center(
                       child: Column(
                           mainAxisAlignment: MainAxisAlignment.center,
                           children: [
                               Text("Analyzed Context", style: TextStyle(color: Colors.white54, fontSize: 12)),
                               SizedBox(height: 4),
                               Text(widget.contextLabel, style: TextStyle(color: Color(0xFF00E5FF), fontSize: 20, fontWeight: FontWeight.bold)),
                           ]
                       )
                   )
               ),
               Expanded(
                   child: ListView(
                       padding: EdgeInsets.all(16),
                       children: [
                           _buildSlider("Speech", _speechVol, Colors.cyan, (v) {
                               setState(() => _speechVol = v);
                               _speechPlayer.setVolume(v);
                           }),
                           // UPDATED: Dynamic Label for Ambience
                           _buildSlider("Ambience", _ambVol, Colors.orange, (v) {
                               setState(() => _ambVol = v);
                               _ambPlayer.setVolume(v);
                           }),
                           _buildSlider("Noise", _noiseVol, Colors.red, (v) {
                               setState(() => _noiseVol = v);
                               _noisePlayer.setVolume(v);
                           }),
                       ],
                   )
               ),
               _buildControls()
            ],
          )
    );
  }

  Widget _buildSlider(String label, double val, Color color, Function(double) onChanged) {
      return Card(
          color: Colors.white10,
          child: Padding(
              padding: EdgeInsets.all(16),
              child: Column(children: [
                  Row(children: [Icon(Icons.volume_up, color: color), SizedBox(width:10), Text(label, style: TextStyle(color: Colors.white))]),
                  Slider(value: val, min: 0, max: 1, activeColor: color, onChanged: onChanged)
              ])
          )
      );
  }

  Widget _buildControls() {
      return Container(
          color: Color(0xFF16213E),
          padding: EdgeInsets.all(20),
          child: Column(children: [
              Slider(
                  value: _position.inSeconds.toDouble(),
                  max: _duration.inSeconds.toDouble() > 0 ? _duration.inSeconds.toDouble() : 1.0,
                  onChanged: (v) {
                      final p = Duration(seconds: v.toInt());
                      _speechPlayer.seek(p);
                      _ambPlayer.seek(p);
                      _noisePlayer.seek(p);
                  }
              ),
              Row(
                  mainAxisAlignment: MainAxisAlignment.center,
                  children: [
                      IconButton(icon: Icon(Icons.stop, size: 40, color: Colors.white54), onPressed: _stopAll),
                      SizedBox(width: 20),
                      IconButton(
                          icon: Icon(_isPlaying ? Icons.pause_circle : Icons.play_circle, size: 70, color: Color(0xFF6C63FF)),
                          onPressed: _togglePlay
                      )
                  ]
              )
          ])
      );
  }
}
