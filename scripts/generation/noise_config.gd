class_name NoiseConfig
extends RefCounted

var elevation_noise: FastNoiseLite
var moisture_noise: FastNoiseLite
var temperature_noise: FastNoiseLite
var detail_noise: FastNoiseLite

func _init(world_seed: int = 0) -> void:
	_setup_elevation(world_seed)
	_setup_moisture(world_seed)
	_setup_temperature(world_seed)
	_setup_detail(world_seed)

func _setup_elevation(world_seed: int) -> void:
	elevation_noise = FastNoiseLite.new()
	elevation_noise.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	elevation_noise.seed = world_seed
	elevation_noise.frequency = 0.008
	elevation_noise.fractal_type = FastNoiseLite.FRACTAL_FBM
	elevation_noise.fractal_octaves = 5
	elevation_noise.fractal_lacunarity = 2.0
	elevation_noise.fractal_gain = 0.5

func _setup_moisture(world_seed: int) -> void:
	moisture_noise = FastNoiseLite.new()
	moisture_noise.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	moisture_noise.seed = world_seed + 1000
	moisture_noise.frequency = 0.005
	moisture_noise.fractal_type = FastNoiseLite.FRACTAL_FBM
	moisture_noise.fractal_octaves = 4
	moisture_noise.fractal_lacunarity = 2.0
	moisture_noise.fractal_gain = 0.5

func _setup_temperature(world_seed: int) -> void:
	temperature_noise = FastNoiseLite.new()
	temperature_noise.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	temperature_noise.seed = world_seed + 2000
	temperature_noise.frequency = 0.003
	temperature_noise.fractal_type = FastNoiseLite.FRACTAL_FBM
	temperature_noise.fractal_octaves = 3
	temperature_noise.fractal_lacunarity = 2.0
	temperature_noise.fractal_gain = 0.5

func _setup_detail(world_seed: int) -> void:
	detail_noise = FastNoiseLite.new()
	detail_noise.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	detail_noise.seed = world_seed + 3000
	detail_noise.frequency = 0.05
	detail_noise.fractal_type = FastNoiseLite.FRACTAL_FBM
	detail_noise.fractal_octaves = 2
	detail_noise.fractal_lacunarity = 2.0
	detail_noise.fractal_gain = 0.5

# Returns normalized value in range [0.0, 1.0]
func get_elevation(x: float, y: float) -> float:
	return (elevation_noise.get_noise_2d(x, y) + 1.0) * 0.5

func get_moisture(x: float, y: float) -> float:
	return (moisture_noise.get_noise_2d(x, y) + 1.0) * 0.5

func get_temperature(x: float, y: float) -> float:
	return (temperature_noise.get_noise_2d(x, y) + 1.0) * 0.5

func get_detail(x: float, y: float) -> float:
	return (detail_noise.get_noise_2d(x, y) + 1.0) * 0.5
