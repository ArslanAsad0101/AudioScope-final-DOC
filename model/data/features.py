import torch
import torch.nn.functional as F
import numpy as np

# --- Configuration ---
# These parameters define how we create the spectrogram.
# We can adjust these later in our config files.
N_FFT = 512       # Window size for the FFT (frequency analysis)
HOP_LENGTH = 128  # How much the window slides each step
WIN_LENGTH = N_FFT  # Usually same as N_FFT

# Create a reusable window tensor (Hann window is common for audio)
# We register it as a buffer so it moves with the model (e.g., to GPU) if needed,
# though here we'll use it directly.
_window = torch.hann_window(WIN_LENGTH)

def waveform_to_stft(waveform_tensor):
    """
    Converts a waveform tensor (audio) into its complex STFT representation.

    Args:
        waveform_tensor (torch.Tensor): Tensor of shape (batch_size, num_samples) or (num_samples,).
                                        Must be on the correct device (CPU or GPU).

    Returns:
        torch.Tensor: Complex STFT tensor of shape (batch_size, freq_bins, time_frames) or (freq_bins, time_frames).
    """
    # Ensure input is at least 2D (batch_size, num_samples)
    if waveform_tensor.dim() == 1:
        waveform_tensor = waveform_tensor.unsqueeze(0)

    # Move window to the same device as the waveform
    window = _window.to(waveform_tensor.device)

    # Calculate the STFT
    stft_result = torch.stft(
        waveform_tensor,
        n_fft=N_FFT,
        hop_length=HOP_LENGTH,
        win_length=WIN_LENGTH,
        window=window,
        center=True,         # Pad input so frames are centered
        pad_mode='reflect',  # How to handle edges
        normalized=False,    # Standard normalization
        onesided=True,       # Only compute positive frequencies (standard for real signals)
        return_complex=True, # Output complex numbers
    )
    return stft_result.squeeze(0) # Remove batch dim if original was 1D

def stft_to_waveform(stft_tensor, length):
    """
    Converts a complex STFT tensor back into a waveform tensor using the inverse STFT.

    Args:
        stft_tensor (torch.Tensor): Complex STFT tensor of shape (batch_size, freq_bins, time_frames) or (freq_bins, time_frames).
        length (int): The expected length of the output waveform in samples. This is needed because iSTFT can have slight length differences due to padding.

    Returns:
        torch.Tensor: Reconstructed waveform tensor of shape (batch_size, num_samples) or (num_samples,).
    """
    # Ensure input is at least 3D (batch_size, freq_bins, time_frames)
    if stft_tensor.dim() == 2:
        stft_tensor = stft_tensor.unsqueeze(0)

    # Move window to the same device as the STFT
    window = _window.to(stft_tensor.device)

    # Calculate the inverse STFT
    waveform = torch.istft(
        stft_tensor,
        n_fft=N_FFT,
        hop_length=HOP_LENGTH,
        win_length=WIN_LENGTH,
        window=window,
        center=True,
        normalized=False,
        onesided=True,
        length=length, # Ensure output matches original length
    )
    return waveform.squeeze(0) # Remove batch dim if original was 2D

def magnitude_phase(stft_tensor):
    """
    Separates a complex STFT tensor into its magnitude and phase components.

    Args:
        stft_tensor (torch.Tensor): Complex STFT tensor.

    Returns:
        tuple(torch.Tensor, torch.Tensor): Magnitude and Phase tensors.
    """
    # Magnitude is the absolute value of the complex number
    magnitude = torch.abs(stft_tensor)
    # Phase is the angle of the complex number
    phase = torch.angle(stft_tensor)
    return magnitude, phase

def magnitude_phase_to_stft(magnitude, phase):
    """
    Recombines magnitude and phase tensors into a complex STFT tensor.

    Args:
        magnitude (torch.Tensor): Magnitude tensor.
        phase (torch.Tensor): Phase tensor.

    Returns:
        torch.Tensor: Complex STFT tensor.
    """
    # Reconstruct the complex number using magnitude and phase
    # Formula: complex_num = magnitude * (cos(phase) + i*sin(phase))
    # PyTorch equivalent: torch.polar(magnitude, phase)
    return torch.polar(magnitude, phase)
