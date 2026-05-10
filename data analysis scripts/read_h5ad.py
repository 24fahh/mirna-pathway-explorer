import scanpy as sc

# File path
file_path = "GO_BP_1.h5ad"

# Read h5ad file
adata = sc.read_h5ad(file_path)

# Print basic info
print(adata)

# View cell/observation metadata
print("\nobs:")
print(adata.obs.head())

# View gene/variable metadata
print("\nvar:")
print(adata.var.head())

# View expression matrix shape
print("\nX shape:")
print(adata.X.shape)

# Check available layers, embeddings, metadata
print("\nlayers:")
print(list(adata.layers.keys()))

print("\nobsm:")
print(list(adata.obsm.keys()))

print("\nuns:")
print(list(adata.uns.keys()))