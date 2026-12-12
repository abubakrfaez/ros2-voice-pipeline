from setuptools import setup

package_name = 'h3_place_server'

setup(
    name=package_name,
    version='0.0.1',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
        ('share/' + package_name + '/config', ['config/places.yaml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='you',
    maintainer_email='you@example.com',
    description='Place name -> PoseStamped service for H3 Navigation',
    license='Apache-2.0',
    entry_points={
        'console_scripts': [
            'place_server_node = h3_place_server.place_server_node:main',
        ],
    },
)
