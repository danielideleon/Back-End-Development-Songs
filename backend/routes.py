from . import app
import os
import json
import pymongo
from flask import jsonify, request, make_response, abort, url_for  # noqa; F401
from pymongo import MongoClient
from bson import json_util
from pymongo.errors import OperationFailure
from pymongo.results import InsertOneResult
from bson.objectid import ObjectId
import sys

SITE_ROOT = os.path.realpath(os.path.dirname(__file__))
json_url = os.path.join(SITE_ROOT, "data", "songs.json")
songs_list: list = json.load(open(json_url))

# client = MongoClient(
#     f"mongodb://{app.config['MONGO_USERNAME']}:{app.config['MONGO_PASSWORD']}@localhost")
mongodb_service = os.environ.get('MONGODB_SERVICE')
mongodb_username = os.environ.get('MONGODB_USERNAME')
mongodb_password = os.environ.get('MONGODB_PASSWORD')
mongodb_port = os.environ.get('MONGODB_PORT')

print(f'The value of MONGODB_SERVICE is: {mongodb_service}')

if mongodb_service == None:
    app.logger.error('Missing MongoDB server in the MONGODB_SERVICE variable')
    # abort(500, 'Missing MongoDB server in the MONGODB_SERVICE variable')
    sys.exit(1)

if mongodb_username and mongodb_password:
    url = f"mongodb://{mongodb_username}:{mongodb_password}@{mongodb_service}"
else:
    url = f"mongodb://{mongodb_service}"


print(f"connecting to url: {url}")

try:
    client = MongoClient(url)
except OperationFailure as e:
    app.logger.error(f"Authentication error: {str(e)}")

db = client.songs
db.songs.drop()
db.songs.insert_many(songs_list)

def parse_json(data):
    return json.loads(json_util.dumps(data))

######################################################################
# INSERT CODE HERE
######################################################################
@app.route("/health", methods=["GET"])
def health():
    """Return health status of the service"""
    return jsonify({"status": "OK"}), 200

@app.route("/count", methods=["GET"])
def count():
    """return length of data"""
    count = db.songs.count_documents({})
    return {"count": count}, 200

@app.route("/song", methods=["GET"])
def songs():
    """Return all songs from the database"""
    # Get all documents from the songs collection
    songs_cursor = db.songs.find({})
    
    # Convert cursor to list and parse JSON to handle ObjectId
    songs_list = list(songs_cursor)
    
    # Return the songs as a JSON response
    return {"songs": parse_json(songs_list)}, 200

@app.route("/song/<id>", methods=["GET"])
def get_song_by_id(id):
    """Return a single song by id"""
    # Try to find the song with id as string first
    song = db.songs.find_one({"id": id})
    
    # If not found, try with id as integer
    if song is None:
        try:
            # Convert id to integer and try again
            id_int = int(id)
            song = db.songs.find_one({"id": id_int})
        except ValueError:
            # If id can't be converted to int, just continue
            pass
    
    # If song not found, return 404
    if song is None:
        return {"message": "song with id not found"}, 404
    
    # Return the song with 200 OK
    return parse_json(song), 200

@app.route("/song/<int:id>", methods=["PUT"])
def update_song(id):
    """Update an existing song by id"""
    # Extract the updated song data from request body
    updated_song = request.get_json()
    
    # Check if the song exists in the database
    existing_song = db.songs.find_one({"id": id})
    
    if existing_song is None:
        # If song not found, return 404 with message
        return {"message": "song not found"}, 404
    
    # Create a copy of existing song without _id for comparison
    existing_copy = existing_song.copy()
    existing_copy.pop('_id', None)  # Remove _id if it exists
    
    # Create a copy of updated song and ensure it has the id
    updated_copy = updated_song.copy()
    if 'id' not in updated_copy:
        updated_copy['id'] = id
    
    # Check if the data is the same (excluding _id)
    if existing_copy == updated_copy:
        # If no changes, return message with 200 OK
        return {"message": "song found, but nothing updated"}, 200
    
    # Ensure the id in the updated data matches the URL id
    updated_song['id'] = id
    
    # Update the song in the database
    db.songs.update_one(
        {"id": id},
        {"$set": updated_song}
    )
    
    # Get the updated song to return
    updated = db.songs.find_one({"id": id})
    
    # Return the updated song with 200 OK
    return parse_json(updated), 200

@app.route("/song", methods=["POST"])
def create_song():
    """Create a new song"""
    # Extract song data from request body
    new_song = request.get_json()
    
    # Check if a song with this id already exists
    existing_song = db.songs.find_one({"id": new_song.get('id')})
    
    if existing_song:
        # If found, return 200 with message that song exists but nothing updated
        return {"message": "song found, but nothing updated"}, 200
    
    # If no duplicate found, insert the new song into the database
    result = db.songs.insert_one(new_song)
    
    # Add the _id to the new_song for response
    new_song['_id'] = result.inserted_id
    
    # Return the new song with 201 Created status
    return parse_json(new_song), 201    

@app.route("/song/<int:id>", methods=["DELETE"])
def delete_song(id):
    """Delete a song by id"""
    # Delete the song from the database
    result = db.songs.delete_one({"id": id})
    
    # Check if any document was deleted
    if result.deleted_count == 0:
        # If no song found, return 404 with message
        return {"message": "song not found"}, 404
    
    # If song was successfully deleted, return empty body with 204 No Content
    return "", 204