import struct
import numpy as np

def convert_hgt_to_simple_format(hgt_file, output_file):
    """Convert HGT to simple binary format that Python can read"""
    
    print(f"📡 Reading {hgt_file}...")
    
    try:
        with open(hgt_file, 'rb') as f:
            data = f.read()
        
        # Parse HGT (3601x3601 16-bit signed integers, big-endian)
        num_samples = 3601
        values = struct.unpack(f'>{num_samples*num_samples}h', data)
        elevation_array = np.array(values).reshape((num_samples, num_samples))
        
        print(f"✅ Loaded elevation data")
        print(f"   Mean elevation: {np.mean(elevation_array):.1f}m")
        print(f"   Min elevation: {np.min(elevation_array):.1f}m")
        print(f"   Max elevation: {np.max(elevation_array):.1f}m")
        
        # Save as numpy binary (much faster to load)
        np.save(output_file, elevation_array)
        print(f"✅ Saved as {output_file}")
        print(f"   File size: {np.save.__sizeof__()/1024/1024:.1f}MB")
        
        return elevation_array
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return None

if __name__ == '__main__':
    # Convert your HGT file
    convert_hgt_to_simple_format('N18E073.hgt', 'pune_elevation.npy')
    print("\n✅ DONE! Now you can use 'pune_elevation.npy' in your app")
