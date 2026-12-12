from setuptools import setup

package_name = 'h6_voice_cmd'

setup(
    name=package_name,
    version='0.0.1',
    packages=[package_name],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='you',
    maintainer_email='you@example.com',
    description='Simple voice command listener for TB3 manipulation',
    license='MIT',
    entry_points={
        'console_scripts': [
            'voice_listener = h6_voice_cmd.voice_listener:main',
        ],
    },
)

