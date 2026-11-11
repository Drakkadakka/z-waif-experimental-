import os
import logging
import numpy as np
import faiss
from sklearn.cluster import MiniBatchKMeans
import traceback
from multiprocessing import cpu_count

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def generate_index_for_mi_test():
    """Generate index files for the mi-test voice model"""
    
    # Configuration
    model_name = "mi-test"
    inp_root = f"./RVC/logs/{model_name}/3_feature768"
    output_path = f"./RVC/assets/indices/{model_name}.index"
    
    logger.info(f"Starting index generation for {model_name}")
    logger.info(f"Reading features from: {inp_root}")
    
    # Check if input directory exists
    if not os.path.exists(inp_root):
        logger.error(f"Feature directory not found: {inp_root}")
        return False
    
    # Load all .npy feature files
    npys = []
    feature_files = sorted([f for f in os.listdir(inp_root) if f.endswith('.npy')])
    
    if not feature_files:
        logger.error("No .npy feature files found!")
        return False
    
    logger.info(f"Found {len(feature_files)} feature files")
    
    for name in feature_files:
        try:
            phone = np.load(os.path.join(inp_root, name))
            npys.append(phone)
            logger.debug(f"Loaded {name} with shape {phone.shape}")
        except Exception as e:
            logger.warning(f"Failed to load {name}: {e}")
            continue
    
    if not npys:
        logger.error("No feature files could be loaded!")
        return False
    
    # Concatenate all features
    big_npy = np.concatenate(npys, 0)
    logger.info(f"Combined features shape: {big_npy.shape}")
    
    # Shuffle the features
    big_npy_idx = np.arange(big_npy.shape[0])
    np.random.shuffle(big_npy_idx)
    big_npy = big_npy[big_npy_idx]
    
    # If we have too many features, use k-means to reduce
    n_cpu = cpu_count()
    if big_npy.shape[0] > 2e5:
        logger.info(f"Reducing {big_npy.shape[0]} features to 10k centers using k-means")
        try:
            big_npy = (
                MiniBatchKMeans(
                    n_clusters=10000,
                    verbose=True,
                    batch_size=256 * n_cpu,
                    compute_labels=False,
                    init="random",
                )
                .fit(big_npy)
                .cluster_centers_
            )
            logger.info(f"Reduced to {big_npy.shape[0]} cluster centers")
        except Exception as e:
            logger.warning(f"K-means failed: {e}")
            logger.info("Proceeding with original features")
    
    # Create output directory if it doesn't exist
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    # Build the index
    feature_dim = big_npy.shape[1]  # Should be 768 for your model
    n_ivf = min(int(16 * np.sqrt(big_npy.shape[0])), big_npy.shape[0] // 39)
    
    logger.info(f"Creating FAISS index with {n_ivf} clusters for {feature_dim}D features")
    index = faiss.index_factory(feature_dim, f"IVF{n_ivf},Flat")
    
    # Train the index
    logger.info("Training index...")
    index_ivf = faiss.extract_index_ivf(index)
    index_ivf.nprobe = 1
    index.train(big_npy)
    
    # Add features to index in batches
    logger.info("Adding features to index...")
    batch_size_add = 8192
    for i in range(0, big_npy.shape[0], batch_size_add):
        index.add(big_npy[i : i + batch_size_add])
        if i % (batch_size_add * 10) == 0:
            logger.info(f"Added {i + batch_size_add}/{big_npy.shape[0]} features")
    
    # Save the index
    faiss.write_index(index, output_path)
    logger.info(f"Index saved to: {output_path}")
    
    return True

if __name__ == "__main__":
    success = generate_index_for_mi_test()
    if success:
        print("✅ Index generation completed successfully!")
        print("📍 Index file location: ./RVC/assets/indices/mi-test.index")
        print("🎵 Your voice clone should now have better quality!")
    else:
        print("❌ Index generation failed. Check the logs above.") 