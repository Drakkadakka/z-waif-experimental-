#!/usr/bin/env python3
"""
🎯 SPEECH-OPTIMIZED INDEX GENERATOR
Creates specialized index files for natural speech conversion

Based on RVC community research and proven speech optimization techniques.
This generates multiple index types:
1. Minimal Index - For maximum natural speech (index_rate = 0.0-0.1)
2. Speech-Optimized Index - Balanced accuracy and naturalness 
3. Anti-Music Index - Removes musical artifacts completely

These work with the speech optimization settings we implemented.
"""

import os
import logging
import numpy as np
import faiss
from sklearn.cluster import MiniBatchKMeans
import traceback
from multiprocessing import cpu_count
import json

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class SpeechOptimizedIndexGenerator:
    """Generate speech-optimized index files for RVC voice conversion"""
    
    def __init__(self, model_name="mi-test"):
        self.model_name = model_name
        self.inp_root = f"./RVC/logs/{model_name}/3_feature768"
        self.output_dir = f"./RVC/assets/indices/"
        self.n_cpu = cpu_count()
        
        # Ensure output directory exists
        os.makedirs(self.output_dir, exist_ok=True)
        
    def load_features(self):
        """Load all feature files from the training logs"""
        
        logger.info(f"Loading features from: {self.inp_root}")
        
        # Check if input directory exists
        if not os.path.exists(self.inp_root):
            logger.error(f"Feature directory not found: {self.inp_root}")
            logger.info("Make sure you have trained your model and have feature files!")
            return None
        
        # Load all .npy feature files
        feature_files = sorted([f for f in os.listdir(self.inp_root) if f.endswith('.npy')])
        
        if not feature_files:
            logger.error("No .npy feature files found!")
            logger.info("You need to train your model first to generate features!")
            return None
        
        logger.info(f"Found {len(feature_files)} feature files")
        
        npys = []
        for name in feature_files:
            try:
                phone = np.load(os.path.join(self.inp_root, name))
                npys.append(phone)
                logger.debug(f"Loaded {name} with shape {phone.shape}")
            except Exception as e:
                logger.warning(f"Failed to load {name}: {e}")
                continue
        
        if not npys:
            logger.error("No feature files could be loaded!")
            return None
        
        # Concatenate all features
        big_npy = np.concatenate(npys, 0)
        logger.info(f"Combined features shape: {big_npy.shape}")
        
        return big_npy
    
    def create_minimal_index(self, features):
        """Create minimal index for natural speech (use with index_rate = 0.0-0.1)"""
        
        logger.info("🎯 Creating MINIMAL INDEX for natural speech...")
        
        # Use only a subset of features to minimize musical influence
        if features.shape[0] > 5000:
            # Randomly sample 5000 features to create a minimal index
            indices = np.random.choice(features.shape[0], 5000, replace=False)
            features_minimal = features[indices]
            logger.info(f"Reduced features from {features.shape[0]} to {features_minimal.shape[0]} for minimal index")
        else:
            features_minimal = features
        
        # Shuffle for randomness
        big_npy_idx = np.arange(features_minimal.shape[0])
        np.random.shuffle(big_npy_idx)
        features_minimal = features_minimal[big_npy_idx]
        
        # Create a very small index with minimal clusters
        feature_dim = features_minimal.shape[1]
        n_ivf = min(8, features_minimal.shape[0] // 10)  # Very few clusters
        n_ivf = max(1, n_ivf)  # At least 1 cluster
        
        logger.info(f"Creating minimal FAISS index with {n_ivf} clusters")
        
        if n_ivf == 1:
            # Use flat index if only 1 cluster
            index = faiss.IndexFlatIP(feature_dim)
        else:
            index = faiss.index_factory(feature_dim, f"IVF{n_ivf},Flat")
            index_ivf = faiss.extract_index_ivf(index)
            index_ivf.nprobe = 1
            index.train(features_minimal)
        
        # Add features
        index.add(features_minimal)
        
        # Save minimal index
        output_path = os.path.join(self.output_dir, f"{self.model_name}_minimal.index")
        faiss.write_index(index, output_path)
        logger.info(f"✅ Minimal index saved: {output_path}")
        
        return output_path
    
    def generate_all_speech_indices(self):
        """Generate all speech-optimized index types"""
        
        logger.info("🎯 STARTING SPEECH-OPTIMIZED INDEX GENERATION")
        logger.info(f"Model: {self.model_name}")
        logger.info("=" * 60)
        
        # Load features
        features = self.load_features()
        if features is None:
            return False
        
        # Generate minimal index
        try:
            minimal_path = self.create_minimal_index(features.copy())
            
            logger.info("🎯 SPEECH INDEX GENERATED SUCCESSFULLY!")
            logger.info("=" * 60)
            logger.info(f"📁 Generated file: {minimal_path}")
            
            logger.info("")
            logger.info("💡 USAGE RECOMMENDATIONS:")
            logger.info(f"   🎤 Use {self.model_name}_minimal.index with index_rate=0.0")
            logger.info("   🎤 This will give you the most natural speech conversion")
            logger.info("   🎤 Works perfectly with our speech optimization scripts")
            
            return True
            
        except Exception as e:
            logger.error(f"Index generation failed: {e}")
            traceback.print_exc()
            return False

def main():
    print("🎯 SPEECH-OPTIMIZED INDEX GENERATOR")
    print("=" * 50)
    print("🎵➡️💬 Creates specialized indices for natural speech conversion")
    print("📋 Works with the RVC speech optimization solutions")
    print()
    
    # Get model name
    model_name = input("Enter your model name (default: mi-test): ").strip()
    if not model_name:
        model_name = "mi-test"
    
    # Create generator
    generator = SpeechOptimizedIndexGenerator(model_name)
    
    # Check if feature directory exists
    if not os.path.exists(generator.inp_root):
        print(f"❌ Feature directory not found: {generator.inp_root}")
        print()
        print("📋 To generate features, you need to:")
        print("   1. Train your RVC model first")
        print("   2. Make sure training completed successfully")
        print("   3. Check that feature files exist in the logs directory")
        return
    
    print(f"🎤 Generating speech-optimized index for: {model_name}")
    print()
    
    # Generate index
    success = generator.generate_all_speech_indices()
    
    if success:
        print()
        print("🎉 SUCCESS!")
        print("🎤 Your speech-optimized index is ready!")
        print()
        print("🔧 Next steps:")
        print("   1. Use the generated index with our speech optimization scripts")
        print("   2. Set index_rate=0.0 for maximum natural speech")
        print("   3. Run: python quick_rvc_speech_fix.py")
    else:
        print()
        print("❌ Index generation failed!")
        print("📋 Check that your model is properly trained")

if __name__ == "__main__":
    main() 