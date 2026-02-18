import torch
import torch.nn.functional as F

def mse_loss(predicted_magnitude, target_magnitude):
    """
    Calculates the Mean Squared Error between predicted and target magnitudes.
    Args:
        predicted_magnitude (torch.Tensor): Model's output magnitude spectrogram.
        target_magnitude (torch.Tensor): Ground truth clean magnitude spectrogram.
    Returns:
        torch.Tensor: The calculated MSE loss (a single scalar value).
    """
    loss = F.mse_loss(predicted_magnitude, target_magnitude)
    return loss

# We can add more complex losses like SI-SDR later if needed.
